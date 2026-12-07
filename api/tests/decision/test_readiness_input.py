import pytest

from app.contracts import Conflict, Fact
from app.decision.readiness_input import MAX_CONFLICTS, build_readiness_request
from tests.decision.states import CAPACITY_CENTS, fact, make_state


def test_builds_request_from_confirmed_facts() -> None:
    built = build_readiness_request(make_state("cus-001", contract_id="ctr-001"))
    assert built.request.model_dump(mode="json") == {
        "customer_id": "cus-001", "context_version": 4, "contract_id": "ctr-001",
        "conditions_version": "v1", "objective": "REDUCE_INSTALLMENT",
        "objective_confirmed": True, "monthly_capacity_cents": CAPACITY_CENTS,
        "capacity_confirmed": True, "conflicts": [],
    }
    assert (built.conflicts_sent, built.conflicts_dropped) == (0, 0)


def test_unconfirmed_objective_and_capacity_flags_false() -> None:
    request = build_readiness_request(
        make_state(objective_confirmed=False, capacity_confirmed=False)
    ).request
    assert request.objective_confirmed is False and request.capacity_confirmed is False
    assert request.objective is not None and request.monthly_capacity_cents == CAPACITY_CENTS


def test_missing_objective_and_capacity_are_absent() -> None:
    request = build_readiness_request(make_state(objective=None, capacity=None)).request
    assert request.objective is None and request.objective_confirmed is False
    assert request.monthly_capacity_cents is None and request.capacity_confirmed is False


@pytest.mark.parametrize("value", [0, -5, 2**60, "1200", True, None, 12.5])
def test_malformed_capacity_fact_is_treated_as_absent(value: object) -> None:
    state = make_state(capacity=None).model_copy(
        update={"facts": [Fact.model_construct(
            field="monthly_payment_capacity", value=value, source="conversation",
            as_of=None, ref=None, confirmed=True,
        )]}
    )
    request = build_readiness_request(state).request
    assert request.monthly_capacity_cents is None and request.capacity_confirmed is False


def test_last_fact_of_a_field_wins() -> None:
    state = make_state(extra_facts=[fact("monthly_payment_capacity", 90_000)])
    assert build_readiness_request(state).request.monthly_capacity_cents == 90_000


def test_malformed_conditions_and_contract_are_absent() -> None:
    state = make_state(conditions="bad value!", contract_id="no spaces allowed")
    request = build_readiness_request(state).request
    assert request.conditions_version is None and request.contract_id is None


def test_conflicts_mapped_capped_and_invalid_fields_dropped() -> None:
    conflicts = [Conflict(field="declared_monthly_income", sources=["a", "b"], blocking=False),
                 Conflict(field="bad field!", sources=["a"], blocking=True),
                 Conflict(field="balance", sources=["a", "b"], blocking=True)]
    conflicts += [Conflict(field=f"f{i}", sources=["a"], blocking=False) for i in range(25)]
    built = build_readiness_request(make_state(conflicts=conflicts))
    sent = built.request.conflicts
    assert len(sent) == MAX_CONFLICTS == built.conflicts_sent
    assert [c.field for c in sent[:2]] == ["balance", "declared_monthly_income"]
    assert sent[0].blocking is True and sent[1].blocking is False
    assert built.conflicts_dropped == len(conflicts) - MAX_CONFLICTS


def test_duplicate_conflict_fields_merge_as_blocking() -> None:
    conflicts = [Conflict(field="x", sources=["a"], blocking=False),
                 Conflict(field="x", sources=["b"], blocking=True)]
    sent = build_readiness_request(make_state(conflicts=conflicts)).request.conflicts
    assert [(c.field, c.blocking) for c in sent] == [("x", True)]


def test_request_fields_come_only_from_state() -> None:
    """A fact whose text mentions other values changes nothing: only the typed fields are read."""
    noisy = fact("note", "capacity 999999 contract ctr-999 cv-evil", confirmed=True)
    base = build_readiness_request(make_state()).request
    assert build_readiness_request(make_state(extra_facts=[noisy])).request == base
