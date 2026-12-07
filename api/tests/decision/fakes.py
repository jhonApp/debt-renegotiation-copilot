"""Fakes for the Decision Worker tests: scripted MCP answers and an in-memory session store."""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from app.contracts import (
    DecisionResponse,
    ReadinessRequest,
    ReadinessResult,
    SimulationRequest,
    SimulationResult,
    ValidatedContextState,
)
from app.errors import SessionConflictError
from app.mcp_client import CallContext
from app.session import SessionRecord


class FakeDecisionMcp:
    """Records the order of calls; answers with a scripted result or raises a scripted error."""

    def __init__(
        self,
        readiness: ReadinessResult | Exception,
        simulation: SimulationResult | Exception | None = None,
    ) -> None:
        self._readiness = readiness
        self._simulation = simulation
        self.calls: list[str] = []
        self.contexts: list[CallContext] = []
        self.readiness_requests: list[ReadinessRequest] = []
        self.simulation_requests: list[SimulationRequest] = []

    async def validate_decision_readiness(
        self, ctx: CallContext, req: ReadinessRequest
    ) -> ReadinessResult:
        self.calls.append("validate_decision_readiness")
        self.contexts.append(ctx)
        self.readiness_requests.append(req)
        if isinstance(self._readiness, Exception):
            raise self._readiness
        return self._readiness

    async def simulate_renegotiation(
        self, ctx: CallContext, req: SimulationRequest
    ) -> SimulationResult:
        self.calls.append("simulate_renegotiation")
        self.contexts.append(ctx)
        self.simulation_requests.append(req)
        if self._simulation is None:
            raise AssertionError("simulate_renegotiation was not expected")
        if isinstance(self._simulation, Exception):
            raise self._simulation
        return self._simulation


@dataclass
class InMemorySessionRepository:
    """Records `save_decision`; can raise a version conflict like the Postgres repository."""

    conflict: bool = False
    saved: list[tuple[UUID, int, DecisionResponse]] = field(default_factory=list)
    log: list[str] = field(default_factory=list)

    async def load(
        self, session_id: UUID, customer_id: str, manager_id: str, *, trace_id: str = "-"
    ) -> SessionRecord:
        raise NotImplementedError

    async def save(
        self, record: SessionRecord, new_state: ValidatedContextState, *, trace_id: str = "-"
    ) -> SessionRecord:
        raise NotImplementedError

    async def save_decision(
        self, session_id: UUID, context_version: int, decision: DecisionResponse,
        *, trace_id: str = "-",
    ) -> None:
        self.log.append("save_decision")
        if self.conflict:
            raise SessionConflictError
        self.saved.append((session_id, context_version, decision))
