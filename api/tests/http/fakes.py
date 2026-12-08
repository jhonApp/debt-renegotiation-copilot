"""Fakes and spies of the RF-09 tests: fake workers, a link checker and call counters."""

from __future__ import annotations

from uuid import UUID

from app.contracts import DecisionResponse, MessageRequest, ReadinessStatus
from app.decision.response import build_response
from app.errors import AppError
from app.mcp_client import CallContext
from app.session import SessionRecord
from tests.decision.states import make_state, readiness_result, simulation_result

SESSION = UUID("5b7f3c1e-0d52-4a8e-9a47-6c2f8b1d9e10")


def record_for(request: MessageRequest, version: int = 1, manager_id: str = "mgr-001") -> SessionRecord:
    state = make_state(request.customer_id, version=version)
    return SessionRecord(request.session_id, request.customer_id, manager_id, version, state)


def decision_for(record: SessionRecord, status: str = "READY") -> DecisionResponse:
    """A valid response for the record; READY carries a simulation."""
    version = record.context_version
    readiness = readiness_result(status, version=version)
    simulation = simulation_result(version=version) if status == "READY" else None
    state = record.state.model_copy(update={"session_id": record.session_id})
    response = build_response(state, readiness, simulation=simulation)
    assert response.readiness.status is ReadinessStatus(status)
    return response


class FakeContextRunner:
    """Satisfies `ContextRunner`: returns a record for the request or raises a scripted error."""

    def __init__(
        self, *, error: Exception | None = None, log: list[str] | None = None, version: int = 1
    ) -> None:
        self.error = error
        self.log = log if log is not None else []
        self.version = version
        self.calls: list[tuple[CallContext, MessageRequest]] = []

    async def run(self, call_ctx: CallContext, request: MessageRequest) -> SessionRecord:
        self.calls.append((call_ctx, request))
        self.log.append("context")
        if self.error is not None:
            raise self.error
        return record_for(request, self.version, call_ctx.manager_id)


class FakeDecisionRunner:
    """Satisfies `DecisionRunner`: answers with a valid response for the record it receives."""

    def __init__(
        self, status: str = "READY", *, error: Exception | None = None,
        log: list[str] | None = None,
    ) -> None:
        self.status = status
        self.error = error
        self.log = log if log is not None else []
        self.calls: list[tuple[CallContext, SessionRecord]] = []

    async def run(self, ctx: CallContext, record: SessionRecord) -> DecisionResponse:
        self.calls.append((ctx, record))
        self.log.append("decision")
        if self.error is not None:
            raise self.error
        return decision_for(record, self.status)


def app_error(code: str = "INTERNAL") -> AppError:
    from app.errors import ErrorCode

    return AppError(ErrorCode(code), "boom with a secret value")
