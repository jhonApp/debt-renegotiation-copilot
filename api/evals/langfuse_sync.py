"""Optional one-way sync of the eval dataset and run to Langfuse (RF-14, ADR-018).

The repo JSONL stays the source of truth. Pure builders map the dataset and the report to items,
runs and scores; `LangfuseDatasetSink` is the only code that knows the Langfuse SDK and imports it
lazily. Nothing secret or heavy is sent: ids, tags, the fictional case content, counts and numbers.
"""

from __future__ import annotations

import sys
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.errors import ConfigError
from app.observability.adapters import require_package
from evals.dataset import Dataset

DEFAULT_HOST = "https://cloud.langfuse.com"
FLUSH_TIMEOUT_S = 5.0
SUITES = ("analyzer", "rag")
DATASET_NAMES = {"analyzer": "itau-evals-analyzer", "rag": "itau-evals-rag"}
SPLITS = ("tune", "heldout", "all")


@dataclass(frozen=True)
class ItemRecord:
    id: str
    dataset: str
    input: dict[str, Any]
    expected_output: dict[str, Any]
    metadata: dict[str, Any]


@dataclass(frozen=True)
class Score:
    name: str
    value: float
    comment: str = ""


@dataclass(frozen=True)
class RunRecord:
    name: str
    suite: str
    dataset: str
    metadata: dict[str, Any]
    case_scores: dict[str, list[Score]] = field(default_factory=dict)
    run_scores: list[Score] = field(default_factory=list)


@dataclass(frozen=True)
class SyncSummary:
    items: int
    runs: int


class DatasetSink(Protocol):
    def upsert_items(
        self, dataset_name: str, items: Sequence[ItemRecord], dataset_version: str
    ) -> None: ...

    def record_run(self, dataset_name: str, run: RunRecord) -> None: ...

    def flush(self, timeout_s: float) -> None: ...


# ------------------------------------------------------------------------- flag and preflight


def sync_enabled(env: Mapping[str, str]) -> bool:
    """Read LANGFUSE_ENABLED like `app.config`: true/1/yes, false/0/no, else a usage error."""
    raw = env.get("LANGFUSE_ENABLED", "").strip().lower()
    if not raw:
        return False
    if raw in ("true", "1", "yes"):
        return True
    if raw in ("false", "0", "no"):
        return False
    raise ConfigError("LANGFUSE_ENABLED must be true or false")


def langfuse_host(env: Mapping[str, str]) -> str:
    return env.get("LANGFUSE_HOST", "").strip() or DEFAULT_HOST


def preflight(env: Mapping[str, str]) -> None:
    """Fail fast, before any suite runs: package, keys and host. Messages never carry a value."""
    require_package("langfuse")
    for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
        if not env.get(name, "").strip():
            raise ConfigError(f"{name} is required when LANGFUSE_ENABLED=true")
    if not langfuse_host(env).startswith(("http://", "https://")):
        raise ConfigError("LANGFUSE_HOST must be an http(s) URL")


# ------------------------------------------------------------------------------ pure mapping


def item_id(suite: str, case_id: str) -> str:
    return f"{suite}--{case_id}"


def _item_metadata(suite: str, case: Any, version: str) -> dict[str, Any]:
    heldout = case.split == "heldout"
    tags = list(case.tags) + (["heldout"] if heldout and "heldout" not in case.tags else [])
    return {"suite": suite, "case_id": case.id, "split": case.split, "heldout": heldout,
            "tags": tags, "dataset_version": version}


def build_items(dataset: Dataset) -> list[ItemRecord]:
    """Every case of both JSONL files as a dataset item (all splits, whatever `--split` ran)."""
    version = dataset.manifest.dataset_version
    items: list[ItemRecord] = []
    for case in dataset.analyzer:
        items.append(ItemRecord(
            id=item_id("analyzer", case.id), dataset=DATASET_NAMES["analyzer"],
            input={"customer_id": case.customer_id, "message": case.message,
                   "mcp": case.mcp.model_dump(mode="json"), "doc_ids": list(case.doc_ids),
                   "prior": case.prior.model_dump(mode="json") if case.prior else None},
            expected_output=case.expected.model_dump(mode="json"),
            metadata=_item_metadata("analyzer", case, version),
        ))
    for rag_case in dataset.rag:
        items.append(ItemRecord(
            id=item_id("rag", rag_case.id), dataset=DATASET_NAMES["rag"],
            input={"customer_id": rag_case.customer_id, "query": rag_case.query},
            expected_output={"relevant": list(rag_case.relevant),
                             "forbidden_customers": list(rag_case.forbidden_customers)},
            metadata=_item_metadata("rag", rag_case, version),
        ))
    return items


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _case_scores(suite: str, row: Mapping[str, Any]) -> list[Score]:
    if suite == "analyzer":
        failed = ", ".join(row.get("failed_graders") or [])
        comment = f"failed graders: {failed}" if failed else ""
        return [Score("pass_rate", float(row["pass_rate"]), comment),
                Score("pass_k", float(row["pass_k"]), comment)]
    scores = [Score("recall", float(row["recall"]))] if row.get("recall") is not None else []
    if row.get("precision") is not None:
        scores.append(Score("precision", float(row["precision"])))
    scores.append(Score("isolation_violations", float(row["isolation_violations"])))
    scores.append(Score("passed", 1.0 if row["passed"] else 0.0))
    return scores


def _run_scores(section: Mapping[str, Any]) -> list[Score]:
    out: list[Score] = []
    for split in SPLITS:
        for name, value in (section.get("metrics", {}).get(split) or {}).items():
            if _number(value):
                out.append(Score(f"{name}.{split}", float(value)))
    return out


def run_name(report: Mapping[str, Any]) -> str:
    stamp = str(report["created_at"]).replace("-", "").replace(":", "")
    return f"{report['prompt_version']}-{_mode(report)}-{report['commit']}-{stamp}"


def _mode(report: Mapping[str, Any]) -> str:
    return "recorded" if report["llm_mode"] == "fake" else str(report["llm_mode"])


def build_runs(report: dict[str, Any]) -> list[RunRecord]:
    """One run per suite with status ok; none when the report was aborted by the cost cap."""
    if report["status"] == "aborted_cost_cap":
        return []
    runs: list[RunRecord] = []
    for suite in SUITES:
        section = report["suites"].get(suite)
        if section is None or section["status"] != "ok":
            continue
        metadata = {
            "prompt_version": report["prompt_version"], "llm_mode": _mode(report),
            "provider": report["provider"], "model": report["model"], "k": report["k"],
            "split": report["split"], "dataset_version": report["dataset_version"],
            "commit": report["commit"], "cost_usd": report["cost_usd"], "suite": suite,
        }
        runs.append(RunRecord(
            name=run_name(report), suite=suite, dataset=DATASET_NAMES[suite], metadata=metadata,
            case_scores={item_id(suite, row["id"]): _case_scores(suite, row)
                         for row in section["case_results"]},
            run_scores=_run_scores(section),
        ))
    return runs


# ------------------------------------------------------------------------------------- sync


def _report_error(exc: BaseException) -> None:
    try:
        print(f"langfuse.sync_error {type(exc).__name__}", file=sys.stderr)
    except Exception:  # noqa: BLE001
        return


def sync_to_langfuse(dataset: Dataset, report: dict[str, Any], sink: DatasetSink) -> SyncSummary:
    """Upsert the items, then record the runs. Raises nothing: each step reports a class name."""
    version = dataset.manifest.dataset_version
    synced_items = synced_runs = 0
    try:
        items = build_items(dataset)
        runs = build_runs(report)
    except Exception as exc:  # noqa: BLE001
        _report_error(exc)
        return SyncSummary(0, 0)
    for suite in SUITES:
        batch = [i for i in items if i.dataset == DATASET_NAMES[suite]]
        try:
            sink.upsert_items(DATASET_NAMES[suite], batch, version)
            synced_items += len(batch)
        except Exception as exc:  # noqa: BLE001
            _report_error(exc)
    for run in runs:
        try:
            sink.record_run(run.dataset, run)
            synced_runs += 1
        except Exception as exc:  # noqa: BLE001
            _report_error(exc)
    try:
        sink.flush(FLUSH_TIMEOUT_S)
    except Exception as exc:  # noqa: BLE001
        _report_error(exc)
    return SyncSummary(synced_items, synced_runs)


# -------------------------------------------------------------------------------- real sink


class LangfuseDatasetSink:
    """The real sink, over the Langfuse 5.x SDK (the only place that knows its call names)."""

    def __init__(self, client: Any) -> None:
        self._client = client

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> LangfuseDatasetSink:
        from langfuse import Langfuse

        return cls(Langfuse(
            public_key=env["LANGFUSE_PUBLIC_KEY"].strip(),
            secret_key=env["LANGFUSE_SECRET_KEY"].strip(),
            base_url=langfuse_host(env),
            timeout=int(FLUSH_TIMEOUT_S),
        ))

    def upsert_items(
        self, dataset_name: str, items: Sequence[ItemRecord], dataset_version: str
    ) -> None:
        self._client.create_dataset(
            name=dataset_name, metadata={"dataset_version": dataset_version}
        )
        for item in items:
            self._client.create_dataset_item(
                dataset_name=dataset_name, id=item.id, input=item.input,
                expected_output=item.expected_output, metadata=item.metadata,
            )

    def record_run(self, dataset_name: str, run: RunRecord) -> None:
        from langfuse import Evaluation

        def replay(*, item: Any, **_: Any) -> dict[str, Any]:
            # The harness already computed the outcome; the model is not called again.
            identifier = item["id"] if isinstance(item, dict) else item.id
            return {"item_id": identifier, "executed": identifier in run.case_scores}

        def per_case(*, metadata: Any = None, **_: Any) -> list[Any]:
            meta = metadata or {}
            key = item_id(str(meta.get("suite", run.suite)), str(meta.get("case_id", "")))
            return [Evaluation(name=s.name, value=s.value, comment=s.comment or None)
                    for s in run.case_scores.get(key, [])]

        def per_run(*, item_results: Any = None, **_: Any) -> list[Any]:
            return [Evaluation(name=s.name, value=s.value) for s in run.run_scores]

        dataset = self._client.get_dataset(dataset_name)
        dataset.run_experiment(
            name=dataset_name, run_name=run.name, task=replay, evaluators=[per_case],
            run_evaluators=[per_run], metadata=run.metadata,
        )

    def flush(self, timeout_s: float) -> None:
        """Flush in a helper thread so a slow backend never blocks longer than the bound."""
        def _flush() -> None:
            try:
                self._client.flush()
            except Exception as exc:  # noqa: BLE001
                _report_error(exc)

        worker = threading.Thread(target=_flush, daemon=True)
        worker.start()
        worker.join(timeout_s)
