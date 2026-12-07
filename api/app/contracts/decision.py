"""HTTP contracts: the request of RF-09 and the final decision response."""

from __future__ import annotations

from typing import Self
from uuid import UUID

from pydantic import Field, model_validator

from app.contracts.common import ContextVersion, Frozen, Id, ReadinessStatus, SchemaVersion
from app.contracts.mcp_tools import Blocker, ReadinessResult, SimulationResult
from app.contracts.state import Conflict, Fact, Hypothesis


class MessageRequest(Frozen):
    schema_version: SchemaVersion = "1"
    session_id: UUID
    customer_id: Id
    message: str = Field(min_length=1, max_length=4000)


class InvestigationTopic(Frozen):
    """A guided question for the manager. RF-08 owns the catalog and its content."""

    code: str
    title: str
    description: str
    question: str
    blocker_refs: list[str]


class Evidence(Frozen):
    facts: list[Fact] = Field(default_factory=list)
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)


class ResponseError(Frozen):
    code: str
    message: str


class DecisionResponse(Frozen):
    schema_version: SchemaVersion = "1"
    session_id: UUID
    context_version: ContextVersion
    readiness: ReadinessResult
    investigation_topics: list[InvestigationTopic] = Field(default_factory=list)
    pending_blockers: list[Blocker] = Field(default_factory=list)
    simulation: SimulationResult | None = None
    evidence: Evidence = Field(default_factory=Evidence)
    errors: list[ResponseError] = Field(default_factory=list)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.simulation is not None and self.readiness.status != ReadinessStatus.READY:
            raise ValueError("simulation requires readiness.status READY")
        if self.readiness.context_version != self.context_version:
            raise ValueError("readiness.context_version must equal context_version")
        if self.simulation is not None and self.simulation.context_version != self.context_version:
            raise ValueError("simulation.context_version must equal context_version")
        return self
