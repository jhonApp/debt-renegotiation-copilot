"""Step C: the simulation request is built from the validated state and the readiness result.

The answer is checked against what was sent: a result for another version, contract, objective
or conditions version is never shown to the manager (docs/security.md T8, T9).
"""

from __future__ import annotations

from pydantic import ValidationError

from app.contracts import (
    ReadinessResult,
    ResponseError,
    SimulationRequest,
    SimulationResult,
    SimulationStatus,
    ValidatedContextState,
)
from app.decision.readiness_input import capacity_of, conditions_version_of
from app.errors import AppError, ErrorCode

# Fixed user-facing texts (pt-BR); the code is the stable part.
_STATUS_MESSAGES: dict[SimulationStatus, str] = {
    SimulationStatus.STALE_CONTEXT: "Os dados mudaram desde a leitura: refaça a análise.",
    SimulationStatus.NO_SCENARIOS: "Nenhum cenário disponível para as condições atuais.",
    SimulationStatus.ERROR: "Não foi possível simular a renegociação.",
}


class DecisionInputError(AppError):
    """A `READY` case lacks an input of the simulation request: a contract violation."""

    def __init__(self, missing: list[str]) -> None:
        super().__init__(
            ErrorCode.CONTRACT_VIOLATION, "simulation input missing: " + ", ".join(missing)
        )
        self.missing = missing


def build_simulation_request(
    state: ValidatedContextState, readiness: ReadinessResult
) -> SimulationRequest:
    capacity = capacity_of(state)
    values: dict[str, object] = {
        "contract_id": readiness.resolved_contract_id,
        "conditions_version": conditions_version_of(state),
        "objective": state.intent.type if state.intent is not None else None,
        "monthly_capacity_cents": capacity[0] if capacity is not None else None,
    }
    missing = [name for name, value in values.items() if value is None]
    if missing:
        raise DecisionInputError(missing)
    try:
        return SimulationRequest.model_validate({
            "customer_id": state.customer_id, "context_version": state.context_version, **values,
        })
    except ValidationError as exc:
        raise DecisionInputError(sorted({str(e["loc"][0]) for e in exc.errors()})) from exc


def validate_simulation(request: SimulationRequest, result: SimulationResult) -> None:
    """Raise CONTRACT_VIOLATION when the result is not about what was asked."""
    sent = {
        "context_version": request.context_version, "contract_id": request.contract_id,
        "objective": request.objective, "conditions_version": request.conditions_version,
    }
    got = {
        "context_version": result.context_version, "contract_id": result.contract_id,
        "objective": result.objective, "conditions_version": result.conditions_version,
    }
    differing = [name for name in sent if sent[name] != got[name]]
    if differing:
        raise AppError(
            ErrorCode.CONTRACT_VIOLATION,
            "simulation does not match the request: " + ", ".join(differing),
        )


def simulation_errors(result: SimulationResult) -> list[ResponseError]:
    """`SUCCESS` adds nothing; every other status is also reported as a response error."""
    if result.status is SimulationStatus.SUCCESS:
        return []
    return [ResponseError(code=result.status.value, message=_STATUS_MESSAGES[result.status])]
