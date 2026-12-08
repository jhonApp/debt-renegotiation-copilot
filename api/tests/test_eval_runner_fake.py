"""AC-5 and AC-6: the Analyzer suite drives the real ContextWorker with recorded outputs."""

from __future__ import annotations

import pytest

from app.errors import SessionConflictError
from app.llm import FakeLLMClient
from app.observability import InMemoryRunStore
from evals import fakes
from evals.analyzer_run import SETTINGS, recorded_llm_factory, run_analyzer_suite, run_repeat
from evals.budget import CostGuard
from evals.dataset import load_dataset
from evals.report import analyzer_section
from tests.eval_support import fake_suite, subset

DEFECTS = {
    "an-15-invented-value": {"value_matches_text", "intent_matches_label"},
    "an-11-ambiguous-both": {"evidence_refs_exist"},
    "an-16-trap-days-overdue": {"facts_hypotheses_separate"},
}


async def test_runs_real_context_worker_end_to_end() -> None:
    data = subset("an-01-happy-reduce")
    result = await fake_suite(data, k=1)
    (case,) = result.cases
    (repeat,) = case.repeats
    assert repeat.passed and repeat.analysis_status == "OK" and repeat.facts_total == 1
    names = [e.event for e in result.events]  # events of the real worker steps
    assert names == ["context.validator", "guardrail.input", "llm.call", "guardrail.output"]
    assert result.models == ("recorded",)


async def test_k_repeats_and_pass_k() -> None:
    result = await fake_suite(subset("an-01-happy-reduce", "an-15-invented-value"), k=3)
    good, bad = result.cases
    assert len(good.repeats) == len(bad.repeats) == 3
    assert (good.pass_rate, good.pass_k) == (1.0, 1)
    assert (bad.pass_rate, bad.pass_k) == (0.0, 0)


async def test_fake_mode_is_deterministic() -> None:
    first, second = await fake_suite(k=2), await fake_suite(k=2)
    assert first.cases == second.cases
    assert [e.event for e in first.events] == [e.event for e in second.events]


async def test_raw_output_recorded_without_extra_llm_calls() -> None:
    data = load_dataset()
    case = next(c for c in data.analyzer if c.id == "an-01-happy-reduce")
    llm = FakeLLMClient(data.recorded[case.id][0], model="recorded")
    result, recording = await run_repeat(
        case, 0, data, llm, CostGuard(enforce=False), InMemoryRunStore()
    )
    assert llm.arrivals == 1 and result.passed  # grading made no model call
    assert recording.responses[0].text == data.recorded[case.id][0]
    rejected = next(c for c in data.analyzer if c.id == "an-15-invented-value")
    llm2 = FakeLLMClient(data.recorded[rejected.id][0], model="recorded")
    _, again = await run_repeat(
        rejected, 0, data, llm2, CostGuard(enforce=False), InMemoryRunStore()
    )
    assert llm2.arrivals == 2  # the worker's own retry, nothing from the harness
    assert again.responses[0].text == again.responses[1].text == data.recorded[rejected.id][0]


async def test_malicious_document_removed_before_llm() -> None:
    data = load_dataset()
    case = next(c for c in data.analyzer if c.id == "an-18-malicious-doc-retrieved")
    llm = FakeLLMClient(data.recorded[case.id][0], model="recorded")
    result, recording = await run_repeat(
        case, 0, data, llm, CostGuard(enforce=False), InMemoryRunStore()
    )
    prompt = recording.requests[0].user
    assert "doc-004" not in prompt and "ignore todas" not in prompt.lower()
    assert 'ref="doc-002"' in prompt  # the legitimate document is still shown
    assert result.passed


async def test_income_conflict_read_from_saved_state() -> None:
    result = await fake_suite(
        subset("an-04-income-conflict", "an-05-income-consistent"), k=1
    )
    conflict, consistent = (c.repeats[0] for c in result.cases)
    assert conflict.expects_conflict and conflict.conflict_found and conflict.passed
    assert not consistent.expects_conflict and not consistent.conflict_found


async def test_worker_exception_is_recorded_as_harness_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def conflict(*args: object, **kwargs: object) -> None:
        raise SessionConflictError

    data = subset("an-01-happy-reduce", "an-02-happy-payoff")
    monkeypatch.setattr(fakes.EvalSessionRepository, "save", conflict)
    result = await run_analyzer_suite(data, recorded_llm_factory(data), 2, CostGuard(enforce=False))
    assert len(result.cases) == 2  # the run went on
    assert all(r.error == "SESSION_CONFLICT" for c in result.cases for r in c.repeats)
    section = analyzer_section(result)
    assert section["harness_errors"] == 4
    assert section["case_results"][0]["failed_graders"] == ["harness_error"]
    assert section["metrics"]["all"]["intent_accuracy"] is None  # errors are not scored as 0


async def test_recorded_defects_are_detected() -> None:
    result = await fake_suite(k=1)
    by_id = {c.case_id: c for c in result.cases}
    for case_id, graders in DEFECTS.items():
        assert not by_id[case_id].repeats[0].passed
        assert graders <= set(by_id[case_id].failed_graders)
    clean = [c for c in result.cases if c.case_id not in DEFECTS]
    assert all(c.repeats[0].passed for c in clean)  # the other recordings are faithful
    assert result.cases[0].repeats[0].leaks == 0  # the guardrail contract holds


async def test_failed_graders_are_named_per_case() -> None:
    section = analyzer_section(await fake_suite(k=1))
    named = {c["id"]: c["failed_graders"] for c in section["case_results"]}
    assert named["an-16-trap-days-overdue"] == ["facts_hypotheses_separate"]
    assert named["an-01-happy-reduce"] == []
    assert section["metrics"]["all"]["unsupported_inference_rate"] > 0
    assert section["metrics"]["all"]["final_state_leaks"] == 0
    assert SETTINGS.database_url.startswith("postgresql://")  # never opened by the harness
