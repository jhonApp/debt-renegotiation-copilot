"""Orchestration of the nine Context Intelligence steps (HLD section 4, ADR-001).

`run` loads the session, gathers structured and semantic context, guards the model input and
output, consolidates a new state and saves it with the optimistic lock. Only session errors
escape: every other failure becomes a saved fallback state that keeps the last valid facts.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal, Protocol

from app.config import Settings
from app.context.analyzer import analyze
from app.context.builder import build_context, rag_query
from app.context.consolidate import ConsolidateInput, consolidate
from app.context.guardrails_input import apply_input_guardrails
from app.context.guardrails_output import emit_output_event, evaluate_output
from app.context.models import GuardrailVerdict
from app.context.validator import validate_context
from app.contracts import (
    AnalysisOutput,
    CustomerContextRequest,
    CustomerContextResponse,
    MessageRequest,
)
from app.errors import AppError, ErrorCode, ToolNotAllowed
from app.llm import LLMClient
from app.mcp_client import CallContext, Role
from app.observability import EventContext, NullObserver, Observer
from app.rag.models import SearchResult
from app.session import SessionRecord, SessionRepository

DENIED = (ErrorCode.NOT_AUTHORIZED, ErrorCode.NOT_FOUND)
MAX_ATTEMPTS = 2  # the first call and one retry with the validation error codes


class ContextMcp(Protocol):
    async def get_customer_context(
        self, ctx: CallContext, req: CustomerContextRequest
    ) -> CustomerContextResponse: ...


class ContextRag(Protocol):
    async def search(self, ctx: EventContext, customer_id: str, query: str) -> SearchResult: ...


def _now() -> datetime:
    return datetime.now(UTC)


class ContextWorker:
    def __init__(
        self,
        repository: SessionRepository,
        mcp: ContextMcp,
        rag: ContextRag,
        llm: LLMClient,
        settings: Settings,
        observer: Observer | None = None,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self._repository = repository
        self._mcp = mcp
        self._rag = rag
        self._llm = llm
        self._settings = settings
        self._observer: Observer = observer if observer is not None else NullObserver()
        self._clock = clock

    async def run(self, call_ctx: CallContext, request: MessageRequest) -> SessionRecord:
        if call_ctx.role is not Role.CONTEXT:
            raise ToolNotAllowed
        trace_id = call_ctx.trace_id
        # (1) session retrieval: a customer mismatch or a database error escapes here.
        record = await self._repository.load(
            request.session_id, request.customer_id, call_ctx.manager_id, trace_id=trace_id
        )
        ctx = EventContext(
            trace_id=trace_id, session_id=str(request.session_id),
            context_version=record.context_version, manager_id=call_ctx.manager_id,
            customer_id=request.customer_id,
        )
        version = record.context_version + 1
        msg_ref = f"msg-{version}"

        # (2) structured retrieval, role CONTEXT only.
        response: CustomerContextResponse | None = None
        try:
            response = await self._mcp.get_customer_context(
                call_ctx, CustomerContextRequest(customer_id=request.customer_id)
            )
        except AppError as exc:
            if exc.code in DENIED:  # nothing goes to RAG or the model
                return await self._save_unchanged(record, version, trace_id)

        # (3) semantic retrieval: a failure is "no documents".
        search: SearchResult | None = None
        try:
            search = await self._rag.search(ctx, request.customer_id, rag_query(request.message))
        except AppError:
            search = None

        # (4) to (6): build, validate, guard the input.
        bundle = build_context(
            msg_ref, request.message, response, search,
            redact_extra=(str(request.session_id), call_ctx.manager_id),
        )
        validate_context(
            record.state, response, self._settings.balance_max_age_hours, self._observer, ctx
        )
        guarded = apply_input_guardrails(
            bundle, self._settings.context_budget_chars, self._observer, ctx
        )

        # (7) and (8): analyze, validate, one retry with the error codes, then fall back.
        verdict: GuardrailVerdict | None = None
        codes: list[str] = []
        attempts = 0
        for attempt in range(1, MAX_ATTEMPTS + 1):
            attempts = attempt
            try:
                result = await analyze(
                    self._llm, guarded, self._observer, ctx, attempt=attempt, error_codes=codes
                )
            except AppError:
                break
            verdict = evaluate_output(result, guarded, bundle.contract_ids)
            if verdict.accepted:
                break
            codes = verdict.error_codes
        if verdict is not None:
            emit_output_event(self._observer, ctx, verdict, retry_used=attempts > 1)
        accepted: AnalysisOutput | None = (
            verdict.output if verdict is not None and verdict.accepted else None
        )

        # (9) consolidate and save once.
        healthy = accepted is not None and response is not None
        status: Literal["OK", "FALLBACK"] = "OK" if healthy else "FALLBACK"
        state = consolidate(ConsolidateInput(
            loaded=record.state, context_version=version, msg_ref=msg_ref, now=self._clock(),
            mcp_facts=bundle.mcp_facts,
            mcp_retrieved_at=response.retrieved_at if response is not None else None,
            output=accepted, kept_doc_ids=guarded.kept_doc_ids, status=status,
            tolerance_pct=self._settings.income_conflict_tolerance_pct,
        ))
        return await self._repository.save(record, state, trace_id=trace_id)

    async def _save_unchanged(
        self, record: SessionRecord, version: int, trace_id: str
    ) -> SessionRecord:
        state = record.state.model_copy(
            update={"context_version": version, "analysis_status": "FALLBACK"}
        )
        return await self._repository.save(record, state, trace_id=trace_id)
