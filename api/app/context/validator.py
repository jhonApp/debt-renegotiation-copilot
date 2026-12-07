"""Step 5, Context Validator: deterministic counts, no LLM and no blocking.

Readiness itself stays in Go (RF-03); these counts only describe the loaded context.
"""

from __future__ import annotations

from app.context.models import ValidationReport
from app.contracts import CustomerContextResponse, ValidatedContextState
from app.observability import EventContext, Observer, make_event

REQUIRED_FIELDS = ("renegotiation_objective", "monthly_payment_capacity")


def validate_context(
    state: ValidatedContextState,
    response: CustomerContextResponse | None,
    balance_max_age_hours: int,
    observer: Observer,
    ctx: EventContext,
) -> ValidationReport:
    confirmed = {f.field for f in state.facts if f.confirmed}
    missing = sum(1 for name in REQUIRED_FIELDS if name not in confirmed)
    limit = balance_max_age_hours * 3600
    stale = 0
    if response is not None:
        stale = sum(1 for c in response.contracts if c.balance_age_seconds > limit)
        if response.customer.income_age_seconds > limit:
            stale += 1
    conflict = sum(1 for c in state.conflicts if c.blocking)
    report = ValidationReport(missing=missing, stale=stale, conflict=conflict)
    observer.emit(
        make_event(
            ctx, "context.validator", "validator", "ok",
            missing=missing, conflict=conflict, stale=stale,
        )
    )
    return report
