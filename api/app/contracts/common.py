"""Shared contract types. Every model is frozen; money is integer cents (ADR-007)."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

SchemaVersion = Literal["1"]

MAX_CENTS = 9_007_199_254_740_991  # 2^53-1: exact in JSON numbers for every client

Id = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
VersionTag = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.-]{1,64}$")]
# Strict ints reject floats (even 1.0) and bools.
Cents = Annotated[StrictInt, Field(ge=0, le=MAX_CENTS)]
PositiveCents = Annotated[StrictInt, Field(ge=1, le=MAX_CENTS)]
ContextVersion = Annotated[StrictInt, Field(ge=0)]
NonNegInt = Annotated[StrictInt, Field(ge=0)]


class Frozen(BaseModel):
    """Base of every contract: immutable and strict about unknown fields.

    `extra="forbid"` makes any drift between the Go JSON and these models fail a test
    instead of passing silently.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")


class ReadinessStatus(StrEnum):
    READY = "READY"
    NOT_READY = "NOT_READY"
    ERROR = "ERROR"
    UNSUPPORTED = "UNSUPPORTED"


class BlockerType(StrEnum):
    MISSING_FIELD = "MISSING_FIELD"
    STALE_DATA = "STALE_DATA"
    CONTRADICTION = "CONTRADICTION"
    UNKNOWN = "UNKNOWN"


class Resolution(StrEnum):
    ASK_CUSTOMER = "ASK_CUSTOMER"
    REFRESH_SYSTEM = "REFRESH_SYSTEM"
    HUMAN_REVIEW = "HUMAN_REVIEW"


class RuleResult(StrEnum):
    PASS = "PASS"
    BLOCK = "BLOCK"
    SKIPPED = "SKIPPED"


class SimulationStatus(StrEnum):
    SUCCESS = "SUCCESS"
    NO_SCENARIOS = "NO_SCENARIOS"
    STALE_CONTEXT = "STALE_CONTEXT"
    ERROR = "ERROR"


class Objective(StrEnum):
    REDUCE_INSTALLMENT = "REDUCE_INSTALLMENT"
    PAY_OFF_FASTER = "PAY_OFF_FASTER"
