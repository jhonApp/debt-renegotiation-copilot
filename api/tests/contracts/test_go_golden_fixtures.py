"""Hand-off tests: the Go golden JSON of RF-02, RF-03 and RF-04 parses into the Python models."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.contracts import (
    CustomerContextResponse,
    ReadinessResult,
    ReadinessStatus,
    SimulationResult,
    SimulationStatus,
)

GOLDEN = (
    Path(__file__).resolve().parents[3] / "mcp-server" / "internal" / "mcptools" / "testdata"
)


def load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((GOLDEN / name).read_text(encoding="utf-8"))
    return data


def test_customer_context_golden_parses() -> None:
    ctx = CustomerContextResponse.model_validate(load("context_cus001.golden.json"))
    assert ctx.customer.customer_id == "cus-001"
    assert ctx.customer.journey_supported is True
    assert ctx.contracts[0].balance_cents == 1800000
    assert ctx.contracts[0].debts[0].days_overdue == 45
    assert [c.condition_id for c in ctx.conditions.items] == ["cond-A", "cond-B"]
    assert ctx.conditions.conditions_version == "v1"
    assert ctx.retrieved_at.tzinfo is not None


def test_readiness_goldens_parse() -> None:
    ready = ReadinessResult.model_validate(load("readiness_ready_cus001.golden.json"))
    assert ready.status is ReadinessStatus.READY
    assert ready.resolved_contract_id == "ctr-001" and not ready.blockers
    assert len(ready.rules) == 5
    not_ready = ReadinessResult.model_validate(load("readiness_notready_cus002.golden.json"))
    assert not_ready.status is ReadinessStatus.NOT_READY
    blocker = not_ready.blockers[0]
    assert (blocker.rule_id, blocker.field, blocker.detail) == (
        "R5", "monthly_payment_capacity", "MISSING",
    )


def test_simulation_golden_parses() -> None:
    sim = SimulationResult.model_validate(load("simulation_success_cus001.golden.json"))
    assert sim.status is SimulationStatus.SUCCESS
    a, b = sim.scenarios
    assert (a.installment_cents, a.total_cents, a.fits_capacity) == (165000, 1980000, False)
    assert (b.installment_cents, b.total_cents, b.fits_capacity) == (97500, 2340000, True)
    assert sim.current_conditions_version == "v1"


@pytest.mark.parametrize(
    ("model", "golden"),
    [
        (CustomerContextResponse, "context_cus001.golden.json"),
        (ReadinessResult, "readiness_ready_cus001.golden.json"),
        (SimulationResult, "simulation_success_cus001.golden.json"),
    ],
)
def test_unknown_field_is_rejected(model: Any, golden: str) -> None:
    drifted = {**load(golden), "added_by_go_later": 1}
    with pytest.raises(ValidationError):
        model.model_validate(drifted)
    nested = load(golden)
    first_list = next(v for v in nested.values() if isinstance(v, list) and v)
    if isinstance(first_list[0], dict):
        first_list[0]["surprise"] = True
        with pytest.raises(ValidationError):
            model.model_validate(nested)
