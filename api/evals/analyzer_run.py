"""Analyzer suite: the real `ContextWorker` over every case, k repeats, graded (spec Section 1).

Per repeat the runner keeps the raw model text of attempt 1 (through `RecordingLLM`), the saved
final state and the run events. No extra model call is made for grading.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from uuid import NAMESPACE_URL, uuid5

from app.config import Settings
from app.context import ContextWorker
from app.context.analyzer import parse_output
from app.contracts import MessageRequest, ValidatedContextState
from app.errors import AppError
from app.llm import FakeLLMClient, LLMClient
from app.mcp_client import CallContext, Role
from app.observability import InMemoryRunStore
from evals.budget import CostCapReached, CostGuard, CostUnknown
from evals.dataset import Dataset
from evals.fakes import NOW, CaseMcp, CaseRag, EvalSessionRepository, RecordingLLM
from evals.graders import (
    evidence_ref_items,
    final_state_leaks,
    grade_conflict,
    grade_evidence_refs,
    grade_facts,
    grade_intent,
    grade_removed_docs,
    grade_separation,
    grade_value_matches_text,
    has_income_conflict,
    unsupported_fact_count,
)
from evals.models import (
    AnalyzerCase,
    AnalyzerSuiteResult,
    CaseResult,
    GraderResult,
    RepeatResult,
    SplitFilter,
    SuiteStatus,
)

LlmFactory = Callable[[AnalyzerCase, int], LLMClient]
SETTINGS = Settings(database_url="postgresql://eval:unused@localhost:5432/unused")  # never opened
MANAGER = "mgr-001"
_REF = re.compile(r'ref="([^"]+)"')


class MissingRecordedOutput(Exception):
    """Fake mode needs a recorded model text for every case."""


def recorded_llm_factory(dataset: Dataset) -> LlmFactory:
    """Fake mode: repeat `r` replays recorded text `r` (the last one repeats). The worker retry
    gets the same text, so a defective recording ends in the fallback, as the real worker would."""

    def factory(case: AnalyzerCase, repeat: int) -> LLMClient:
        texts = dataset.recorded.get(case.id)
        if not texts:
            raise MissingRecordedOutput(case.id)
        return FakeLLMClient(texts[min(repeat, len(texts) - 1)], model="recorded")

    return factory


def check_recorded(dataset: Dataset, cases: list[AnalyzerCase]) -> None:
    for case in cases:
        if not dataset.recorded.get(case.id):
            raise MissingRecordedOutput(case.id)


def shown_refs(llm: RecordingLLM) -> set[str]:
    """Reference ids present in the first prompt the model saw (message and kept documents)."""
    return set(_REF.findall(llm.requests[0].user)) if llm.requests else set()


def grade_repeat(
    case: AnalyzerCase, repeat: int, state: ValidatedContextState, llm: RecordingLLM, msg_ref: str
) -> RepeatResult:
    raw = parse_output(llm.responses[0].text) if llm.responses else None
    shown = shown_refs(llm)
    allowed = shown | set(case.mcp.contract_ids)
    expected = case.expected
    graders: list[GraderResult] = [
        grade_evidence_refs(raw, allowed),
        grade_value_matches_text(raw, case.message),
        grade_intent(state, expected.intent),
        grade_conflict(state, expected.conflict),
    ]
    facts = grade_facts(state, expected.facts)
    if expected.facts:
        graders.append(facts)
    if expected.absent_fields:
        graders.append(grade_separation(state, expected.absent_fields))
    if expected.removed_doc_ids:
        graders.append(grade_removed_docs(expected.removed_doc_ids, shown, state))
    ref_items, ref_bad = evidence_ref_items(raw, allowed) if raw else (0, 0)
    raw_facts, unsupported = unsupported_fact_count(raw, case.message) if raw else (0, 0)
    return RepeatResult(
        case_id=case.id, split=case.split, repeat=repeat, analysis_status=state.analysis_status,
        intent_ok=grade_intent(state, expected.intent).passed,
        facts_found=facts.checked - facts.failed, facts_total=facts.checked,
        ref_items=ref_items, ref_bad=ref_bad, raw_facts=raw_facts, unsupported_facts=unsupported,
        leaks=final_state_leaks(state, case.message, msg_ref),
        expects_conflict=expected.conflict, conflict_found=has_income_conflict(state),
        failed_graders=tuple(g.name for g in graders if not g.passed),
    )


def error_code(exc: Exception) -> str:
    """A code only: never the message, which could carry content."""
    code = getattr(exc, "code", None)
    return str(code.value) if isinstance(exc, AppError) and code is not None else type(exc).__name__


async def run_repeat(
    case: AnalyzerCase, repeat: int, dataset: Dataset, llm: LLMClient, guard: CostGuard,
    store: InMemoryRunStore,
) -> tuple[RepeatResult, RecordingLLM]:
    recording = RecordingLLM(llm, guard)
    session_id = uuid5(NAMESPACE_URL, f"eval/{case.id}/{repeat}")
    worker = ContextWorker(
        EvalSessionRepository(case, session_id), CaseMcp(case), CaseRag(case, dataset.docs),
        recording, SETTINGS, store, clock=lambda: NOW,
    )
    ctx = CallContext(
        trace_id=f"ev-{case.id}-{repeat}", session_id=str(session_id), manager_id=MANAGER,
        role=Role.CONTEXT,
    )
    try:
        record = await worker.run(ctx, MessageRequest(
            session_id=session_id, customer_id=case.customer_id, message=case.message
        ))
    except (CostCapReached, CostUnknown):
        raise
    except Exception as exc:  # a worker failure is a harness error: recorded, the run goes on
        failed = RepeatResult(case.id, case.split, repeat, error=error_code(exc))
        return failed, recording
    msg_ref = f"msg-{record.context_version}"
    return grade_repeat(case, repeat, record.state, recording, msg_ref), recording


async def run_analyzer_suite(
    dataset: Dataset, llm: LlmFactory, k: int, guard: CostGuard, split: SplitFilter = "all"
) -> AnalyzerSuiteResult:
    store = InMemoryRunStore(max_runs=1_000_000)
    cases = [c for c in dataset.analyzer if split == "all" or c.split == split]
    done: list[CaseResult] = []
    models: list[str] = []
    status = SuiteStatus("ok")
    try:
        for case in cases:
            repeats: list[RepeatResult] = []
            for repeat in range(k):
                result, recording = await run_repeat(
                    case, repeat, dataset, llm(case, repeat), guard, store
                )
                repeats.append(result)
                if recording.model not in models:
                    models.append(recording.model)
            done.append(CaseResult(case.id, case.split, tuple(repeats)))
    except CostCapReached:
        status = SuiteStatus("aborted_cost_cap", "cost cap reached")
    except CostUnknown:
        status = SuiteStatus("aborted_cost_cap", "unknown cost, the cap cannot be proven")
    return AnalyzerSuiteResult(
        status=status, cases=tuple(done), events=tuple(store.all_events()), calls=guard.calls,
        cost_usd=guard.spent_usd if guard.enforce else None, models=tuple(models),
    )
