import pytest

from app.contracts import SimulationStatus
from app.decision.simulation import (
    DecisionInputError,
    build_simulation_request,
    simulation_errors,
    validate_simulation,
)
from app.errors import AppError, ErrorCode
from tests.decision.states import (
    CAPACITY_CENTS,
    make_state,
    readiness_result,
    simulation_result,
)


def test_builds_request_from_state_and_readiness() -> None:
    request = build_simulation_request(make_state("cus-001"), readiness_result("READY"))
    assert request.model_dump(mode="json") == {
        "customer_id": "cus-001", "context_version": 4, "contract_id": "ctr-001",
        "conditions_version": "v1", "objective": "REDUCE_INSTALLMENT",
        "monthly_capacity_cents": CAPACITY_CENTS,
    }


@pytest.mark.parametrize(
    ("state", "readiness", "missing"),
    [
        (make_state(conditions=None), readiness_result("READY"), "conditions_version"),
        (make_state(capacity=None), readiness_result("READY"), "monthly_capacity_cents"),
        (make_state(objective=None), readiness_result("READY"), "objective"),
        (make_state(), readiness_result("READY", contract=None), "contract_id"),
    ],
)
def test_missing_input_raises_decision_input_error(
    state: object, readiness: object, missing: str
) -> None:
    with pytest.raises(DecisionInputError) as info:
        build_simulation_request(state, readiness)  # type: ignore[arg-type]
    assert info.value.code is ErrorCode.CONTRACT_VIOLATION and info.value.missing == [missing]


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"version": 5}, "context_version"),
        ({"contract": "ctr-999"}, "contract_id"),
        ({"objective": "PAY_OFF_FASTER"}, "objective"),
        ({"conditions": "v9"}, "conditions_version"),
    ],
)
def test_result_mismatch_is_contract_violation(override: dict[str, object], field: str) -> None:
    request = build_simulation_request(make_state(), readiness_result("READY"))
    validate_simulation(request, simulation_result())  # the matching result passes
    with pytest.raises(AppError) as info:
        validate_simulation(request, simulation_result(**override))  # type: ignore[arg-type]
    assert info.value.code is ErrorCode.CONTRACT_VIOLATION and field in info.value.message


def test_non_success_statuses_become_response_errors() -> None:
    assert simulation_errors(simulation_result("SUCCESS")) == []
    for status in (SimulationStatus.STALE_CONTEXT, SimulationStatus.NO_SCENARIOS,
                   SimulationStatus.ERROR):
        (error,) = simulation_errors(simulation_result(status.value))
        assert error.code == status.value and error.message
