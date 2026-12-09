"""RF-14 AC-4 to AC-9: mapping of the dataset and the report to Langfuse, with fakes only."""

from __future__ import annotations

import asyncio
import json
import threading
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import pytest

from evals import __main__ as cli
from evals.dataset import Dataset, load_dataset
from evals.langfuse_sync import (
    DATASET_NAMES,
    DatasetSink,
    ItemRecord,
    LangfuseDatasetSink,
    RunRecord,
    build_items,
    build_runs,
    sync_to_langfuse,
)
from evals.report import build_report
from tests.eval_support import fake_suite, temp_dir

FIXED_NOW = datetime(2026, 12, 9, 15, 0, 0, tzinfo=UTC)


class FakeDatasetSink:
    """Records what would be sent; same upsert-by-id semantics as Langfuse."""

    def __init__(self, fail: bool = False) -> None:
        self.items: dict[str, ItemRecord] = {}
        self.upserts = 0
        self.runs: list[RunRecord] = []
        self.fail = fail
        self.flushed: list[float] = []

    def upsert_items(
        self, dataset_name: str, items: Sequence[ItemRecord], dataset_version: str
    ) -> None:
        if self.fail:
            raise RuntimeError("boom with a secret message")
        self.upserts += 1
        for item in items:
            self.items[item.id] = item

    def record_run(self, dataset_name: str, run: RunRecord) -> None:
        if self.fail:
            raise RuntimeError("boom with a secret message")
        self.runs.append(run)

    def flush(self, timeout_s: float) -> None:
        self.flushed.append(timeout_s)


class FakeExperimentDataset:
    def __init__(self, client: FakeLangfuse, name: str) -> None:
        self.client, self.name = client, name

    def run_experiment(self, **kwargs: Any) -> None:
        items = [{"id": i["id"], **i} for i in self.client.items if i["dataset_name"] == self.name]
        evaluations: list[Any] = []
        for item in items:
            output = kwargs["task"](item=item)
            for evaluator in kwargs["evaluators"]:
                evaluations += evaluator(
                    input=item["input"], output=output, expected_output=item["expected_output"],
                    metadata=item["metadata"],
                )
        run_level = [e for r in kwargs["run_evaluators"] for e in r(item_results=[])]
        self.client.experiments.append(
            {"dataset": self.name, "kwargs": kwargs, "evaluations": evaluations,
             "run_evaluations": run_level}
        )


class FakeLangfuse:
    """Records the SDK calls the real sink makes (same names as langfuse 5.3.0)."""

    def __init__(self) -> None:
        self.datasets: list[dict[str, Any]] = []
        self.items: list[dict[str, Any]] = []
        self.experiments: list[dict[str, Any]] = []
        self.flush_calls = 0

    def create_dataset(self, **kwargs: Any) -> None:
        self.datasets.append(kwargs)

    def create_dataset_item(self, **kwargs: Any) -> None:
        self.items = [i for i in self.items if i["id"] != kwargs["id"]] + [kwargs]

    def get_dataset(self, name: str) -> FakeExperimentDataset:
        return FakeExperimentDataset(self, name)

    def flush(self) -> None:
        self.flush_calls += 1

    def payload(self) -> str:
        """Everything the client received, serialized."""
        evaluations = [
            [{"name": e.name, "value": e.value, "comment": e.comment}
             for e in x["evaluations"] + x["run_evaluations"]] for x in self.experiments
        ]
        runs = [{"dataset": x["dataset"], **{k: v for k, v in x["kwargs"].items()
                                              if k in ("name", "run_name", "metadata")}}
                for x in self.experiments]
        return json.dumps([self.datasets, self.items, runs, evaluations], default=str)


@pytest.fixture(scope="module")
def dataset() -> Dataset:
    return load_dataset()


@pytest.fixture(scope="module")
def fake_report(dataset: Dataset) -> dict[str, Any]:
    result = asyncio.run(fake_suite(dataset))
    return build_report(
        llm_mode="fake", provider="fake", model="recorded", k=3, cost_cap_usd=0.3,
        dataset_version="1", commit="abc1234", analyzer=result, rag=None, now=FIXED_NOW,
    )


def test_items_cover_all_cases_with_prefixed_ids(dataset: Dataset) -> None:
    items = build_items(dataset)
    ids = [i.id for i in items]
    assert len(ids) == len(set(ids)) == len(dataset.analyzer) + len(dataset.rag)
    assert {f"analyzer--{c.id}" for c in dataset.analyzer} <= set(ids)
    assert {f"rag--{c.id}" for c in dataset.rag} <= set(ids)
    first = next(i for i in items if i.id == f"analyzer--{dataset.analyzer[0].id}")
    assert first.dataset == DATASET_NAMES["analyzer"]
    assert set(first.input) == {"customer_id", "message", "mcp", "doc_ids", "prior"}
    assert set(first.expected_output) >= {"intent", "facts", "absent_fields", "conflict"}
    assert set(first.metadata) == {"suite", "case_id", "split", "heldout", "tags",
                                   "dataset_version"}
    rag = next(i for i in items if i.dataset == DATASET_NAMES["rag"])
    assert set(rag.input) == {"customer_id", "query"}
    assert set(rag.expected_output) == {"relevant", "forbidden_customers"}


def test_second_sync_reuses_same_ids(dataset: Dataset, fake_report: dict[str, Any]) -> None:
    sink = FakeDatasetSink()
    first = sync_to_langfuse(dataset, fake_report, sink)
    count = len(sink.items)
    second = sync_to_langfuse(dataset, fake_report, sink)
    assert first.items == second.items == count and len(sink.items) == count
    assert sink.upserts == 4


def test_items_synced_even_with_split_filter(dataset: Dataset) -> None:
    result = asyncio.run(fake_suite(dataset))
    report = build_report(
        llm_mode="fake", provider="fake", model="recorded", k=3, cost_cap_usd=0.3,
        dataset_version="1", commit="abc1234", analyzer=result, rag=None, split="heldout",
        now=FIXED_NOW,
    )
    sink = FakeDatasetSink()
    summary = sync_to_langfuse(dataset, report, sink)
    assert summary.items == len(dataset.analyzer) + len(dataset.rag)
    assert any(i.metadata["split"] == "tune" for i in sink.items.values())
    assert sink.runs[0].metadata["split"] == "heldout"


def test_heldout_cases_flagged(dataset: Dataset) -> None:
    items = build_items(dataset)
    heldout = [i for i in items if i.metadata["heldout"]]
    assert sum(i.dataset == DATASET_NAMES["analyzer"] for i in heldout) == 6
    assert sum(i.dataset == DATASET_NAMES["rag"] for i in heldout) == 5
    assert all("heldout" in i.metadata["tags"] and i.metadata["split"] == "heldout"
               for i in heldout)
    tune = [i for i in items if not i.metadata["heldout"]]
    assert tune and all("heldout" not in i.metadata["tags"] for i in tune)
    assert not any(c.split == "tune" and "heldout" in c.tags for c in dataset.analyzer)


def test_run_name_and_metadata(fake_report: dict[str, Any]) -> None:
    (run,) = build_runs(fake_report)
    assert run.name == f"{fake_report['prompt_version']}-recorded-abc1234-20261209T150000Z"
    assert run.suite == "analyzer" and run.dataset == DATASET_NAMES["analyzer"]
    assert run.metadata == {
        "prompt_version": fake_report["prompt_version"], "llm_mode": "recorded",
        "provider": "fake", "model": "recorded", "k": 3, "split": "all", "dataset_version": "1",
        "commit": "abc1234", "cost_usd": fake_report["cost_usd"], "suite": "analyzer",
    }


def test_fake_mode_marked_recorded(fake_report: dict[str, Any]) -> None:
    assert fake_report["llm_mode"] == "fake"
    assert all(r.metadata["llm_mode"] == "recorded" for r in build_runs(fake_report))
    real = {**fake_report, "llm_mode": "real"}
    assert build_runs(real)[0].metadata["llm_mode"] == "real"


def test_aborted_report_has_no_run(dataset: Dataset, fake_report: dict[str, Any]) -> None:
    aborted = {**fake_report, "status": "aborted_cost_cap"}
    assert build_runs(aborted) == []
    sink = FakeDatasetSink()
    summary = sync_to_langfuse(dataset, aborted, sink)
    assert summary.runs == 0 and summary.items > 0 and not sink.runs


def test_analyzer_case_scores(fake_report: dict[str, Any]) -> None:
    (run,) = build_runs(fake_report)
    rows = fake_report["suites"]["analyzer"]["case_results"]
    assert set(run.case_scores) == {f"analyzer--{r['id']}" for r in rows}
    failing = next(r for r in rows if r["failed_graders"])
    scores = {s.name: s for s in run.case_scores[f"analyzer--{failing['id']}"]}
    assert set(scores) == {"pass_rate", "pass_k"}
    assert scores["pass_rate"].value == failing["pass_rate"]
    assert failing["failed_graders"][0] in scores["pass_k"].comment


def test_rag_case_scores_skip_null(fake_report: dict[str, Any]) -> None:
    rows = [
        {"id": "r-1", "split": "tune", "recall": 1.0, "precision": None,
         "isolation_violations": 0, "retrieved": [], "passed": True},
        {"id": "r-2", "split": "tune", "recall": None, "precision": 0.5,
         "isolation_violations": 2, "retrieved": [], "passed": False},
    ]
    report = {**fake_report, "suites": {"rag": {
        "status": "ok", "metrics": {"all": {"cases": 2, "recall_at_k": 1.0, "mrr": None}},
        "case_results": rows}}}
    (run,) = build_runs(report)
    one = {s.name: s.value for s in run.case_scores["rag--r-1"]}
    two = {s.name: s.value for s in run.case_scores["rag--r-2"]}
    assert one == {"recall": 1.0, "isolation_violations": 0.0, "passed": 1.0}
    assert two == {"precision": 0.5, "isolation_violations": 2.0, "passed": 0.0}
    assert {s.name for s in run.run_scores} == {"cases.all", "recall_at_k.all"}


def test_run_level_scores_from_metrics(fake_report: dict[str, Any]) -> None:
    (run,) = build_runs(fake_report)
    metrics = fake_report["suites"]["analyzer"]["metrics"]
    expected = {f"{n}.{s}": v for s in ("tune", "heldout", "all")
                for n, v in metrics[s].items() if isinstance(v, (int, float))}
    assert {s.name: s.value for s in run.run_scores} == expected
    assert "intent_accuracy.all" in expected and "intent_accuracy.heldout" in expected


def test_payload_has_no_secrets_or_model_text(dataset: Dataset) -> None:
    secrets = {"LANGFUSE_PUBLIC_KEY": "pk-lf-SENTINEL-1", "LANGFUSE_SECRET_KEY": "sk-lf-SENTINEL-2",
               "OPENROUTER_API_KEY": "sk-or-SENTINEL-3", "LANGFUSE_ENABLED": "true",
               "LANGFUSE_HOST": "https://sentinel-host.example"}
    client = FakeLangfuse()
    with temp_dir() as out:
        code = cli.main(["--suite", "analyzer", "--out", str(out)], env=secrets,
                        sink_factory=lambda env: LangfuseDatasetSink(client))
    assert code == 0 and client.experiments
    payload = client.payload()
    for value in list(secrets.values())[:3] + ["sentinel-host"]:
        assert value not in payload
    recorded = next(iter(dataset.recorded.values()))[0]
    assert recorded not in payload
    assert "OPENROUTER" not in payload and "LANGFUSE" not in payload


def test_real_sink_calls_sdk_names_and_replays(dataset: Dataset, fake_report: dict[str, Any]) -> None:
    client = FakeLangfuse()
    sink: DatasetSink = LangfuseDatasetSink(client)
    summary = sync_to_langfuse(dataset, fake_report, sink)
    assert summary.items == len(dataset.analyzer) + len(dataset.rag) and summary.runs == 1
    assert {d["name"] for d in client.datasets} == set(DATASET_NAMES.values())
    assert all(d["metadata"] == {"dataset_version": "1"} for d in client.datasets)
    (experiment,) = client.experiments
    assert experiment["kwargs"]["run_name"].startswith(fake_report["prompt_version"])
    names = {e.name for e in experiment["evaluations"]}
    assert names == {"pass_rate", "pass_k"}
    assert {e.name for e in experiment["run_evaluations"]} >= {"intent_accuracy.all"}
    assert client.flush_calls == 1


def test_flush_is_bounded() -> None:
    gate = threading.Event()

    class Stuck:
        def flush(self) -> None:
            gate.wait(30)

    started = time.perf_counter()
    LangfuseDatasetSink(Stuck()).flush(0.2)
    assert time.perf_counter() - started < 3
    gate.set()


def test_sink_failures_are_swallowed_with_class_only(
    dataset: Dataset, fake_report: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    summary = sync_to_langfuse(dataset, fake_report, FakeDatasetSink(fail=True))
    err = capsys.readouterr().err
    assert summary.items == 0 and summary.runs == 0
    assert "langfuse.sync_error RuntimeError" in err and "secret message" not in err


