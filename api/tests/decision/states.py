"""Fictional `ValidatedContextState` builders for the demo scenarios (PRD section 7)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.contracts import Conflict, Fact, Intent, ValidatedContextState

SESSION_ID = UUID("5b7f3c1e-0d52-4a8e-9a47-6c2f8b1d9e10")
CONDITIONS_VERSION = "v1"
CAPACITY_CENTS = 120_000


def fact(field: str, value: Any, *, confirmed: bool = True, source: str = "conversation") -> Fact:
    return Fact(field=field, value=value, source=source, confirmed=confirmed)


def conditions_fact(version: str = CONDITIONS_VERSION) -> Fact:
    return fact("conditions_version", version, source="mcp", confirmed=False)


def make_state(
    customer_id: str = "cus-001",
    *,
    version: int = 4,
    objective: str | None = "REDUCE_INSTALLMENT",
    objective_confirmed: bool = True,
    capacity: int | None = CAPACITY_CENTS,
    capacity_confirmed: bool = True,
    conditions: str | None = CONDITIONS_VERSION,
    contract_id: str | None = None,
    conflicts: list[Conflict] | None = None,
    extra_facts: list[Fact] | None = None,
) -> ValidatedContextState:
    facts: list[Fact] = []
    if objective is not None:
        facts.append(fact("renegotiation_objective", objective, confirmed=objective_confirmed))
    if capacity is not None:
        facts.append(fact("monthly_payment_capacity", capacity, confirmed=capacity_confirmed))
    if conditions is not None:
        facts.append(conditions_fact(conditions))
    if contract_id is not None:
        facts.append(fact("contract_id", contract_id, source="mcp", confirmed=False))
    facts.extend(extra_facts or [])
    intent = (
        Intent.model_validate({"type": objective, "evidence_refs": ["msg-1"]})
        if objective is not None
        else None
    )
    return ValidatedContextState(
        session_id=SESSION_ID, customer_id=customer_id, context_version=version, intent=intent,
        facts=facts, conflicts=conflicts or [],
    )


def ready_state(customer_id: str = "cus-001", **over: Any) -> ValidatedContextState:
    return make_state(customer_id, **over)


def missing_capacity_state(customer_id: str = "cus-002", **over: Any) -> ValidatedContextState:
    return make_state(customer_id, capacity=None, **over)


def income_conflict_state(customer_id: str = "cus-003", **over: Any) -> ValidatedContextState:
    conflict = Conflict(
        field="declared_monthly_income", sources=["conversation", "mcp"], blocking=True
    )
    return make_state(customer_id, conflicts=[conflict], **over)


def stale_balance_state(customer_id: str = "cus-004", **over: Any) -> ValidatedContextState:
    return make_state(customer_id, **over)


def unsupported_state(customer_id: str = "cus-005", **over: Any) -> ValidatedContextState:
    return make_state(customer_id, **over)
