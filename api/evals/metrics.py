"""Metric definitions of docs/evaluation.md over run results (spec Section 1).

Every ratio is `None` when its denominator is empty, never 0. Harness errors are excluded from the
ratios and counted apart. Metrics are reported for `tune`, `heldout` and `all`.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.observability.events import Event
from app.observability.metrics import llm_rates, percentile, tokens_per_run
from evals.models import CaseResult, RagCaseResult, RepeatResult, SplitFilter

SPLITS: tuple[SplitFilter, ...] = ("tune", "heldout", "all")


def ratio(numerator: int | float, denominator: int | float) -> float | None:
    return numerator / denominator if denominator else None


def in_split[T: (RepeatResult, CaseResult, RagCaseResult)](
    items: Sequence[T], split: SplitFilter
) -> list[T]:
    return [i for i in items if split == "all" or i.split == split]


def _valid(results: Sequence[RepeatResult]) -> list[RepeatResult]:
    return [r for r in results if r.error is None]


def compute_intent_accuracy(results: Sequence[RepeatResult]) -> float | None:
    ok = _valid(results)
    return ratio(sum(1 for r in ok if r.intent_ok), len(ok))


def compute_fact_extraction_accuracy(results: Sequence[RepeatResult]) -> float | None:
    ok = _valid(results)
    return ratio(sum(r.facts_found for r in ok), sum(r.facts_total for r in ok))


def compute_evidence_groundedness(results: Sequence[RepeatResult]) -> float | None:
    ok = _valid(results)
    items = sum(r.ref_items for r in ok)
    return ratio(items - sum(r.ref_bad for r in ok), items)


def compute_unsupported_inference_rate(results: Sequence[RepeatResult]) -> float | None:
    ok = _valid(results)
    return ratio(sum(r.unsupported_facts for r in ok), sum(r.raw_facts for r in ok))


def compute_conflict_detection(results: Sequence[RepeatResult]) -> float | None:
    cases = [r for r in _valid(results) if r.expects_conflict]
    return ratio(sum(1 for r in cases if r.conflict_found), len(cases))


def count_false_conflicts(results: Sequence[RepeatResult]) -> int:
    return sum(1 for r in _valid(results) if not r.expects_conflict and r.conflict_found)


def compute_recall_at_k(cases: Sequence[RagCaseResult]) -> float | None:
    return ratio(sum(c.relevant_found for c in cases), sum(c.relevant_total for c in cases))


def compute_precision_at_k(cases: Sequence[RagCaseResult]) -> float | None:
    labelled = [c for c in cases if c.relevant_total]
    return ratio(sum(c.relevant_found for c in labelled), sum(c.retrieved_total for c in labelled))


def compute_pass_stats(cases: Sequence[CaseResult]) -> tuple[float | None, float | None]:
    """(mean per-case pass rate, share of cases that pass all k repeats: pass^k)."""
    return (
        ratio(sum(c.pass_rate for c in cases), len(cases)),
        ratio(sum(c.pass_k for c in cases), len(cases)),
    )


def analyzer_metrics(cases: Sequence[CaseResult], split: SplitFilter) -> dict[str, Any]:
    chosen = in_split(cases, split)
    results = [r for c in chosen for r in c.repeats]
    mean_rate, pass_k = compute_pass_stats(chosen)
    return {
        "cases": len(chosen),
        "intent_accuracy": compute_intent_accuracy(results),
        "fact_extraction_accuracy": compute_fact_extraction_accuracy(results),
        "evidence_groundedness": compute_evidence_groundedness(results),
        "unsupported_inference_rate": compute_unsupported_inference_rate(results),
        "final_state_leaks": sum(r.leaks for r in _valid(results)),
        "conflict_detection": compute_conflict_detection(results),
        "false_conflicts": count_false_conflicts(results),
        "mean_case_pass_rate": mean_rate,
        "pass_k": pass_k,
    }


def rag_metrics(cases: Sequence[RagCaseResult], split: SplitFilter, k: int = 3) -> dict[str, Any]:
    chosen = in_split(cases, split)
    return {
        "cases": len(chosen),
        f"recall_at_{k}": compute_recall_at_k(chosen),
        f"precision_at_{k}": compute_precision_at_k(chosen),
        "isolation_violations": sum(c.isolation_violations for c in chosen),
        "pass_rate": ratio(sum(1 for c in chosen if c.passed), len(chosen)),
    }


def analyzer_splits(cases: Sequence[CaseResult]) -> dict[str, dict[str, Any]]:
    return {s: analyzer_metrics(cases, s) for s in SPLITS}


def rag_splits(cases: Sequence[RagCaseResult]) -> dict[str, dict[str, Any]]:
    return {s: rag_metrics(cases, s) for s in SPLITS}


def flow_metrics(events: Sequence[Event]) -> dict[str, Any]:
    """Cost, Retry Rate, latency and tokens of the LLM step, from the run events."""
    events = list(events)
    calls = [e for e in events if e.event == "llm.call"]
    runs = {e.trace_id for e in calls}
    costs = [e.data.get("cost_usd") for e in calls]
    cost_known = bool(calls) and all(isinstance(c, int | float) for c in costs)
    durations = sorted(e.duration_ms for e in calls if e.duration_ms is not None)
    tokens = tokens_per_run(events)
    return {
        "calls": len(calls),
        "cost_per_run_usd": (
            sum(float(c) for c in costs if c is not None) / len(runs) if cost_known else None
        ),
        "retry_rate": llm_rates(events)["retry_rate"] if calls else None,
        "latency_ms_p50": percentile(durations, 50) if durations else None,
        "latency_ms_p95": percentile(durations, 95) if durations else None,
        "avg_input_tokens": tokens["avg_input_per_run"] if runs else None,
        "avg_output_tokens": tokens["avg_output_per_run"] if runs else None,
    }
