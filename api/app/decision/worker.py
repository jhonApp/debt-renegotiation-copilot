"""The Decision Worker: steps A to F as one deterministic run (ADR-001, ADR-006).

No LLM, no RAG, no HTTP. Every failure of a Go call becomes a valid `DecisionResponse` (controlled
failure); only the session errors of the persist step escape (`SessionConflictError`, `INTERNAL`).
"""

from __future__ import annotations

import time
from typing import Any, Protocol

from pydantic import ValidationError

from app.contracts import (
    DecisionResponse,
    ReadinessRequest,
    ReadinessResult,
    ResponseError,
    SimulationRequest,
    SimulationResult,
    ValidatedContextState,
)
from app.decision.events import DecisionEvents
from app.decision.investigation import build_topics
from app.decision.readiness_input import build_readiness_request
from app.decision.response import (
    build_response,
    failure_message,
    failure_response,
    human_referral_error,
    validate_response,
)
from app.decision.routing import Route, route_for
from app.decision.simulation import (
    DecisionInputError,
    build_simulation_request,
    simulation_errors,
    validate_simulation,
)
from app.errors import AppError, ErrorCode
from app.mcp_client import CallContext
from app.observability import EventContext, NullObserver, Observer
from app.session import SessionRecord, SessionRepository

READINESS_ERROR = "READINESS_ERROR"


class DecisionMcp(Protocol):  # satisfied by McpClient
    async def validate_decision_readiness(
        self, ctx: CallContext, req: ReadinessRequest
    ) -> ReadinessResult: ...

    async def simulate_renegotiation(
        self, ctx: CallContext, req: SimulationRequest
    ) -> SimulationResult: ...


class DecisionWorker:
    def __init__(
        self, mcp: DecisionMcp, sessions: SessionRepository, observer: Observer | None = None
    ) -> None:
        self._mcp = mcp
        self._sessions = sessions
        self._observer: Observer = observer if observer is not None else NullObserver()

    async def run(self, ctx: CallContext, record: SessionRecord) -> DecisionResponse:
        """Steps A to F. Returns the decision already persisted in `sessions.decision`."""
        events = DecisionEvents(
            self._observer,
            EventContext(
                trace_id=ctx.trace_id, session_id=str(record.session_id),
                context_version=record.context_version, manager_id=ctx.manager_id,
                customer_id=record.customer_id,
            ),
        )
        response = await self._decide(ctx, record, events)
        # Step F: before returning, for every outcome. A stale version raises and returns nothing.
        await self._sessions.save_decision(
            record.session_id, record.context_version, response, trace_id=ctx.trace_id
        )
        return response

    async def _decide(
        self, ctx: CallContext, record: SessionRecord, events: DecisionEvents
    ) -> DecisionResponse:
        state = record.state
        if state.context_version != record.context_version:
            events.validation(["RV7"])
            return self._failure(record, ErrorCode.CONTRACT_VIOLATION.value)

        built = build_readiness_request(state)
        start = time.perf_counter()
        try:
            readiness = await self._mcp.validate_decision_readiness(ctx, built.request)
        except AppError as exc:
            events.readiness(built, start, None, exc.code.value)
            return self._failure(record, exc.code.value)
        events.readiness(built, start, readiness)

        route = route_for(readiness.status)
        events.routing(route, readiness)
        response = await self._branch(ctx, record, readiness, route, events)
        return self._validated(response, record, events)

    async def _branch(
        self, ctx: CallContext, record: SessionRecord, readiness: ReadinessResult, route: Route,
        events: DecisionEvents,
    ) -> DecisionResponse | None:
        state = record.state
        match route:
            case Route.SIMULATE:
                return await self._simulate(ctx, record, readiness, events)
            case Route.INVESTIGATE:
                outcome = build_topics(readiness.blockers)
                events.investigation(outcome)
                return _build(state, readiness, topics=outcome)
            case Route.CONTROLLED_FAILURE:
                errors = [ResponseError(code=e.code, message=e.message) for e in readiness.errors]
                errors = errors or [
                    ResponseError(code=READINESS_ERROR, message=failure_message(READINESS_ERROR))
                ]
                return _build(state, readiness, errors=errors)
            case Route.HUMAN_REFERRAL:
                return _build(state, readiness, errors=[human_referral_error()])
            case _:
                raise AssertionError(f"unhandled route: {route!r}")

    async def _simulate(
        self, ctx: CallContext, record: SessionRecord, readiness: ReadinessResult,
        events: DecisionEvents,
    ) -> DecisionResponse | None:
        """Step C. Only reached when readiness is READY."""
        state = record.state
        start = time.perf_counter()
        try:
            request = build_simulation_request(state, readiness)
        except DecisionInputError as exc:
            events.simulation(start, None, exc.code.value)
            return self._failure(record, exc.code.value)
        try:
            result = await self._mcp.simulate_renegotiation(ctx, request)
        except AppError as exc:
            events.simulation(start, None, exc.code.value)
            error = ResponseError(code=exc.code.value, message=failure_message(exc.code.value))
            return _build(state, readiness, errors=[error])
        try:
            validate_simulation(request, result)
        except AppError as exc:
            events.simulation(start, None, exc.code.value)
            return self._failure(record, exc.code.value)
        events.simulation(start, result)
        return _build(state, readiness, simulation=result, errors=simulation_errors(result))

    def _validated(
        self, response: DecisionResponse | None, record: SessionRecord, events: DecisionEvents
    ) -> DecisionResponse:
        """Step E: a response that breaks a rule is replaced by a controlled failure."""
        if response is None:
            violated = ["RV1"]
        else:
            violated = validate_response(response, record.state, record.context_version)
        events.validation(violated)
        if response is None or violated:
            return self._failure(record, ErrorCode.CONTRACT_VIOLATION.value)
        return response

    @staticmethod
    def _failure(record: SessionRecord, code: str) -> DecisionResponse:
        return failure_response(record.state, code, context_version=record.context_version)


def _build(
    state: ValidatedContextState, readiness: ReadinessResult, **parts: Any
) -> DecisionResponse | None:
    """Step D. `None` means the contract itself rejected the parts (rule RV1)."""
    try:
        return build_response(state, readiness, **parts)
    except ValidationError:
        return None
