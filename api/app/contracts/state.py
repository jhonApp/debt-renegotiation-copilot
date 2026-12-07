"""Session state persisted in `sessions.state` (produced by RF-07)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, StrictBool, StrictInt, StrictStr

from app.contracts.common import ContextVersion, Frozen, Id, Objective, SchemaVersion

FactValue = StrictStr | StrictInt | StrictBool | None  # money facts are integer cents


class Intent(Frozen):
    type: Objective
    evidence_refs: list[str] = Field(min_length=1)


class Fact(Frozen):
    field: str
    value: FactValue
    source: str
    as_of: datetime | None = None
    ref: str | None = None
    confirmed: bool = False


class Hypothesis(Frozen):
    statement: str
    evidence_refs: list[str] = Field(min_length=1)


class Conflict(Frozen):
    field: str
    sources: list[str]
    blocking: bool


class Gap(Frozen):
    field: str


class Sources(Frozen):
    mcp_as_of: datetime | None = None
    rag_doc_ids: list[str] = Field(default_factory=list)


class ValidatedContextState(Frozen):
    schema_version: SchemaVersion = "1"
    session_id: UUID
    customer_id: Id
    context_version: ContextVersion
    intent: Intent | None = None
    facts: list[Fact] = Field(default_factory=list)
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)
    gaps: list[Gap] = Field(default_factory=list)
    sources: Sources = Field(default_factory=Sources)
    analysis_status: Literal["OK", "FALLBACK"] = "OK"


def empty_state(session_id: UUID, customer_id: str) -> ValidatedContextState:
    """The state of a session that has never been saved (context_version 0)."""
    return ValidatedContextState(session_id=session_id, customer_id=customer_id, context_version=0)
