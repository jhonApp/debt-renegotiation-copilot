"""Step A input: the validated state becomes the `validate_decision_readiness` request.

Every argument comes from `ValidatedContextState`; the conversation text is never read here.
Facts follow the conventions of the RF-08 spec (Section 6): the last fact of a field wins and a
value of the wrong type counts as absent, so readiness answers `MISSING_FIELD` instead of the
call failing with `INVALID_ARGS`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.contracts import ConflictInput, Fact, ReadinessRequest, ValidatedContextState
from app.contracts.common import MAX_CENTS

CAPACITY_FIELD = "monthly_payment_capacity"
OBJECTIVE_FIELD = "renegotiation_objective"
CONDITIONS_FIELD = "conditions_version"
CONTRACT_FIELD = "contract_id"
MAX_CONFLICTS = 20  # the limit of the Go tool

_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_VERSION_TAG = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


@dataclass(frozen=True)
class ReadinessInput:
    request: ReadinessRequest
    conflicts_sent: int
    conflicts_dropped: int


def latest_fact(state: ValidatedContextState, field: str) -> Fact | None:
    """The last fact of `field` in the state, or None."""
    found: Fact | None = None
    for fact in state.facts:
        if fact.field == field:
            found = fact
    return found


def fact_text(state: ValidatedContextState, field: str, pattern: re.Pattern[str]) -> str | None:
    fact = latest_fact(state, field)
    if fact is None or not isinstance(fact.value, str) or not pattern.match(fact.value):
        return None
    return fact.value


def conditions_version_of(state: ValidatedContextState) -> str | None:
    return fact_text(state, CONDITIONS_FIELD, _VERSION_TAG)


def contract_id_of(state: ValidatedContextState) -> str | None:
    return fact_text(state, CONTRACT_FIELD, _ID)


def capacity_of(state: ValidatedContextState) -> tuple[int, bool] | None:
    """(cents, confirmed) when the capacity fact holds a positive integer within range."""
    fact = latest_fact(state, CAPACITY_FIELD)
    if fact is None or isinstance(fact.value, bool) or not isinstance(fact.value, int):
        return None
    if not 1 <= fact.value <= MAX_CENTS:
        return None
    return fact.value, fact.confirmed


def objective_confirmed(state: ValidatedContextState) -> bool:
    fact = latest_fact(state, OBJECTIVE_FIELD)
    return state.intent is not None and fact is not None and fact.confirmed


def _conflicts(state: ValidatedContextState) -> tuple[list[ConflictInput], int]:
    """Valid entries (blocking first, one per field, capped) and how many were dropped."""
    by_field: dict[str, bool] = {}
    for conflict in state.conflicts:
        if _VERSION_TAG.match(conflict.field):
            by_field[conflict.field] = by_field.get(conflict.field, False) or conflict.blocking
    ordered = sorted(by_field.items(), key=lambda item: not item[1])  # stable: blocking first
    kept = [ConflictInput(field=field, blocking=blocking) for field, blocking in ordered]
    kept = kept[:MAX_CONFLICTS]
    return kept, len(state.conflicts) - len(kept)


def build_readiness_request(state: ValidatedContextState) -> ReadinessInput:
    capacity = capacity_of(state)
    conflicts, dropped = _conflicts(state)
    request = ReadinessRequest(
        customer_id=state.customer_id,
        context_version=state.context_version,
        contract_id=contract_id_of(state),
        conditions_version=conditions_version_of(state),
        objective=state.intent.type if state.intent is not None else None,
        objective_confirmed=objective_confirmed(state),
        monthly_capacity_cents=capacity[0] if capacity is not None else None,
        capacity_confirmed=capacity[1] if capacity is not None else False,
        conflicts=conflicts,
    )
    return ReadinessInput(request, conflicts_sent=len(conflicts), conflicts_dropped=dropped)
