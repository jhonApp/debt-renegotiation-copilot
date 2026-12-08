"""AC-4 and AC-8: metric definitions on hand-built results (no key, no database)."""

from __future__ import annotations

from typing import Any

from app.observability import EventContext, make_event
from evals.metrics import (
    analyzer_metrics,
    analyzer_splits,
    compute_conflict_detection,
    compute_evidence_groundedness,
    compute_fact_extraction_accuracy,
    compute_intent_accuracy,
    compute_pass_stats,
    compute_precision_at_k,
    compute_recall_at_k,
    compute_unsupported_inference_rate,
    count_false_conflicts,
    flow_metrics,
    rag_splits,
)
from evals.models import CaseResult, RagCaseResult, RepeatResult


def rep(case: str = "c", split: Any = "tune", repeat: int = 0, **over: Any) -> RepeatResult:
    return RepeatResult(case_id=case, split=split, repeat=repeat, **over)


def case(results: list[RepeatResult]) -> CaseResult:
    return CaseResult(results[0].case_id, results[0].split, tuple(results))


def test_intent_accuracy() -> None:
    results = [rep(intent_ok=True), rep(intent_ok=True), rep(intent_ok=False), rep(error="E")]
    assert compute_intent_accuracy(results) == 2 / 3  # the harness error is not counted


def test_fact_extraction_accuracy() -> None:
    results = [rep(facts_found=1, facts_total=1), rep(facts_found=1, facts_total=2),
               rep(facts_found=0, facts_total=0)]
    assert compute_fact_extraction_accuracy(results) == 2 / 3


def test_groundedness_and_unsupported_rate() -> None:
    results = [rep(ref_items=4, ref_bad=1, raw_facts=2, unsupported_facts=1),
               rep(ref_items=2, ref_bad=0, raw_facts=2, unsupported_facts=0)]
    assert compute_evidence_groundedness(results) == 5 / 6
    assert compute_unsupported_inference_rate(results) == 1 / 4
    metrics = analyzer_metrics([case([rep(leaks=2)])], "all")
    assert metrics["final_state_leaks"] == 2


def test_conflict_detection_and_false_conflicts() -> None:
    results = [
        rep(expects_conflict=True, conflict_found=True),
        rep(expects_conflict=True, conflict_found=False),
        rep(expects_conflict=False, conflict_found=True),
        rep(expects_conflict=False, conflict_found=False),
    ]
    assert compute_conflict_detection(results) == 0.5
    assert count_false_conflicts(results) == 1


def test_recall_and_precision_at_k() -> None:
    def rag(found: int, total: int, got: int, split: Any = "tune") -> RagCaseResult:
        return RagCaseResult("r", split, total, found, got, 0, (), found == total)

    cases = [rag(1, 1, 3), rag(1, 2, 3), rag(0, 0, 3)]  # the last has no label: excluded
    assert compute_recall_at_k(cases) == 2 / 3
    assert compute_precision_at_k(cases) == 2 / 6


def test_pass_rate_and_pass_k() -> None:
    steady = case([rep("a", repeat=i) for i in range(3)])
    flaky = case([rep("b", repeat=0), rep("b", repeat=1, failed_graders=("conflict_detected",)),
                  rep("b", repeat=2)])
    assert steady.pass_rate == 1.0 and steady.pass_k == 1
    assert flaky.pass_rate == 2 / 3 and flaky.pass_k == 0
    assert flaky.failed_graders == ["conflict_detected"]
    mean, pass_k = compute_pass_stats([steady, flaky])
    assert mean == (1.0 + 2 / 3) / 2 and pass_k == 0.5  # shown next to each other
    errored = case([rep("c", error="SessionConflict")])
    assert errored.pass_rate == 0.0 and errored.failed_graders == ["harness_error"]


def test_splits_are_reported_separately() -> None:
    tune = case([rep("a", "tune", intent_ok=True)])
    held = case([rep("b", "heldout", intent_ok=False)])
    splits = analyzer_splits([tune, held])
    assert splits["tune"]["intent_accuracy"] == 1.0
    assert splits["heldout"]["intent_accuracy"] == 0.0
    assert splits["all"]["intent_accuracy"] == 0.5
    assert (splits["tune"]["cases"], splits["heldout"]["cases"], splits["all"]["cases"]) == (1, 1, 2)
    rag = [RagCaseResult("r1", "tune", 1, 1, 3, 0, (), True),
           RagCaseResult("r2", "heldout", 1, 0, 3, 1, (), False)]
    out = rag_splits(rag)
    assert out["tune"]["recall_at_3"] == 1.0 and out["heldout"]["recall_at_3"] == 0.0
    assert out["all"]["isolation_violations"] == 1


def test_empty_denominators_are_none_not_zero() -> None:
    assert compute_intent_accuracy([]) is None
    assert compute_fact_extraction_accuracy([rep(facts_total=0)]) is None
    assert compute_evidence_groundedness([rep()]) is None
    assert compute_unsupported_inference_rate([rep()]) is None
    assert compute_conflict_detection([rep(expects_conflict=False)]) is None
    assert compute_recall_at_k([]) is None and compute_precision_at_k([]) is None
    assert compute_pass_stats([]) == (None, None)
    empty = analyzer_splits([])["heldout"]
    assert empty["intent_accuracy"] is None and empty["mean_case_pass_rate"] is None
    assert flow_metrics([])["cost_per_run_usd"] is None


def llm_event(trace: str, attempt: int, cost: float | None, ms: int, tin: int = 100, tout: int = 20):  # type: ignore[no-untyped-def]
    return make_event(
        EventContext(trace_id=trace), "llm.call", "analyzer", "ok", duration_ms=ms,
        attempt=attempt, input_tokens=tin, output_tokens=tout, retries=0, cost_usd=cost,
    )


def test_flow_metrics_cost_retry_latency_tokens() -> None:
    events = [
        llm_event("t1", 1, 0.001, 100), llm_event("t1", 2, 0.001, 300),
        llm_event("t2", 1, 0.002, 200), llm_event("t3", 1, 0.001, 400),
    ]
    flow = flow_metrics(events)
    assert flow["calls"] == 4
    assert abs(flow["cost_per_run_usd"] - 0.005 / 3) < 1e-12
    assert flow["retry_rate"] == 1 / 3  # one of three runs needed a second attempt
    assert (flow["latency_ms_p50"], flow["latency_ms_p95"]) == (200, 400)
    assert flow["avg_input_tokens"] == 400 / 3 and flow["avg_output_tokens"] == 80 / 3
    unknown = flow_metrics([llm_event("t1", 1, None, 10)])
    assert unknown["cost_per_run_usd"] is None  # unknown cost is never reported as 0
