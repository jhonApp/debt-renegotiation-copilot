"""AC-8 and AC-9: report content, formats, baseline rules, and what must never be in it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.context.analyzer import PROMPT_VERSION, SYSTEM_PROMPT
from evals.dataset import load_dataset
from evals.models import RagCaseResult, RagSuiteResult, SuiteStatus
from evals.report import ReportError, build_report, write_report
from tests.eval_support import fake_suite, temp_dir


async def make_report(mode: str = "fake") -> dict[str, Any]:
    result = await fake_suite(k=2)
    rag = RagSuiteResult(
        SuiteStatus("ok"), (RagCaseResult("rag-x", "tune", 1, 1, 3, 0, ("doc-002",), True),)
    )
    return build_report(
        llm_mode=mode, provider="openrouter" if mode == "real" else "fake",
        model="model-x" if mode == "real" else "recorded", k=2, cost_cap_usd=0.25,
        dataset_version="1", commit="abc1234", analyzer=result, rag=rag,
    )


async def test_report_has_model_prompt_dataset_version_k() -> None:
    report = await make_report()
    assert report["model"] == "recorded" and report["prompt_version"] == PROMPT_VERSION
    assert (report["dataset_version"], report["k"], report["llm_mode"]) == ("1", 2, "fake")
    assert report["commit"] == "abc1234" and report["report_version"] == "1"
    metrics = report["suites"]["analyzer"]["metrics"]
    assert set(metrics) == {"tune", "heldout", "all"}
    assert report["suites"]["rag"]["metrics"]["all"]["recall_at_3"] == 1.0


async def test_report_json_and_markdown_match() -> None:
    report = await make_report()
    with temp_dir() as out:
        paths = write_report(report, out)
        assert sorted(p.suffix for p in paths) == [".json", ".md"]
        loaded = json.loads(next(p for p in paths if p.suffix == ".json").read_text("utf-8"))
        markdown = next(p for p in paths if p.suffix == ".md").read_text("utf-8")
    assert loaded == report
    all_metrics = report["suites"]["analyzer"]["metrics"]["all"]
    assert f"{all_metrics['intent_accuracy']:.3f}" in markdown
    assert "an-16-trap-days-overdue" in markdown and "facts_hypotheses_separate" in markdown
    assert "model: recorded" in markdown and "dataset version: 1" in markdown


async def test_fake_report_is_labelled_not_quality() -> None:
    report = await make_report()
    assert "not model quality" in report["notice"]
    assert "not model quality" in json.dumps(report)
    real = await make_report("real")
    assert "notice" not in real


async def test_baseline_refuses_fake_and_overwrite() -> None:
    with temp_dir() as out:
        with pytest.raises(ReportError, match="real"):
            write_report(await make_report("fake"), out, baseline=True)
        assert not list(out.iterdir())  # nothing written
        real = await make_report("real")
        written = write_report(real, out, baseline=True)
        assert {p.name for p in written} >= {"baseline.json", "baseline.md"}
        before = (out / "baseline.json").read_text(encoding="utf-8")
        with pytest.raises(ReportError, match="--force"):
            write_report(real, out, baseline=True)
        assert (out / "baseline.json").read_text(encoding="utf-8") == before
        write_report(real, out, baseline=True, force=True)
        aborted = dict(real, status="aborted_cost_cap")
        with pytest.raises(ReportError):
            write_report(aborted, out, baseline=True, force=True)


def walk(value: Any, path: str = "") -> list[str]:
    if isinstance(value, dict):
        return [k for key, v in value.items() for k in [f"{path}/{key}", *walk(v, f"{path}/{key}")]]
    if isinstance(value, list):
        return [k for v in value for k in walk(v, path)]
    return []


async def test_report_has_no_thresholds() -> None:
    keys = " ".join(walk(await make_report())).lower()
    for word in ("threshold", "target", "min_", "max_", "goal"):
        assert word not in keys


async def test_report_has_no_prompt_or_model_text() -> None:
    report = await make_report()
    text = json.dumps(report, ensure_ascii=False)
    dataset = load_dataset()
    assert SYSTEM_PROMPT[:60] not in text
    for case in dataset.analyzer:
        assert case.message not in text
    for texts in dataset.recorded.values():
        assert texts[0] not in text
    assert "untrusted_message" not in text and "api_key" not in text.lower()


async def test_deferred_metrics_are_listed_with_reason() -> None:
    report = await make_report()
    deferred = {d["metric"]: d["reason"] for d in report["deferred"]}
    assert set(deferred) == {
        "tool_selection_accuracy", "resolution_rate", "tool_success_rate", "argument_accuracy"
    }
    assert all(deferred.values())
    with temp_dir() as out:
        markdown = Path(next(p for p in write_report(report, out) if p.suffix == ".md")).read_text(
            "utf-8"
        )
    assert "tool_selection_accuracy" in markdown and "RF-09" in markdown
