"""Models of the three Go MCP tools. Responses mirror the Go JSON exactly (extra="forbid").

Requests do not carry `manager_id`, `session_id` or `trace_id`: the client injects them from the
CallContext so a caller cannot forget or forge them.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.contracts.common import (
    BlockerType,
    Cents,
    ContextVersion,
    Frozen,
    Id,
    NonNegInt,
    Objective,
    PositiveCents,
    ReadinessStatus,
    Resolution,
    RuleResult,
    SchemaVersion,
    SimulationStatus,
    VersionTag,
)

# ---------------------------------------------------------------- get_customer_context (RF-02)


class CustomerContextRequest(Frozen):
    customer_id: Id


class CustomerBlock(Frozen):
    customer_id: str
    name: str
    segment: str
    declared_monthly_income_cents: Cents
    income_as_of: datetime
    income_age_seconds: NonNegInt
    journey_supported: bool
    source: str


class DebtBlock(Frozen):
    debt_id: str
    amount_cents: Cents
    days_overdue: NonNegInt
    as_of: datetime
    age_seconds: NonNegInt


class ContractBlock(Frozen):
    contract_id: str
    product: str
    status: str
    balance_cents: Cents
    balance_as_of: datetime
    balance_age_seconds: NonNegInt
    source: str
    debts: list[DebtBlock]


class ConditionBlock(Frozen):
    condition_id: str
    label: str
    term_months: NonNegInt
    charges_cents: Cents
    valid_from: datetime
    source: str


class ConditionsBlock(Frozen):
    conditions_version: str
    items: list[ConditionBlock]


class CustomerContextResponse(Frozen):
    schema_version: SchemaVersion
    retrieved_at: datetime
    customer: CustomerBlock
    contracts: list[ContractBlock]
    conditions: ConditionsBlock


# ------------------------------------------------------------ validate_decision_readiness (RF-03)


class ConflictInput(Frozen):
    field: VersionTag
    blocking: bool


class ReadinessRequest(Frozen):
    customer_id: Id
    context_version: ContextVersion
    contract_id: Id | None = None
    conditions_version: VersionTag | None = None
    objective: Objective | None = None
    objective_confirmed: bool = False
    monthly_capacity_cents: PositiveCents | None = None
    capacity_confirmed: bool = False
    conflicts: list[ConflictInput] = Field(default_factory=list, max_length=20)


class RuleOutcome(Frozen):
    rule_id: str
    result: RuleResult


class Blocker(Frozen):
    rule_id: str | None
    field: str
    type: BlockerType
    resolution: Resolution
    detail: str | None = None


class ReadinessErrorEntry(Frozen):
    rule_id: str
    code: str
    message: str


class ReadinessResult(Frozen):
    schema_version: SchemaVersion
    status: ReadinessStatus
    context_version: ContextVersion
    resolved_contract_id: str | None
    rules: list[RuleOutcome]
    blockers: list[Blocker]
    errors: list[ReadinessErrorEntry]


# --------------------------------------------------------------- simulate_renegotiation (RF-04)


class SimulationRequest(Frozen):
    customer_id: Id
    context_version: ContextVersion
    contract_id: Id
    conditions_version: VersionTag
    objective: Objective
    monthly_capacity_cents: PositiveCents


class Scenario(Frozen):
    condition_id: str
    label: str
    term_months: NonNegInt
    charges_cents: Cents
    total_cents: Cents
    installment_cents: Cents
    fits_capacity: bool


class SimulationErrorEntry(Frozen):
    code: str
    message: str


class SimulationResult(Frozen):
    schema_version: SchemaVersion
    status: SimulationStatus
    context_version: ContextVersion
    contract_id: str
    objective: Objective
    conditions_version: str
    current_conditions_version: str | None
    balance_cents: Cents
    monthly_capacity_cents: PositiveCents
    scenarios: list[Scenario]
    errors: list[SimulationErrorEntry]


# ------------------------------------------------------------------------------ error body


class ToolErrorBody(Frozen):
    """The JSON of every Go `isError` result."""

    error_code: str
    message: str
    trace_id: str
