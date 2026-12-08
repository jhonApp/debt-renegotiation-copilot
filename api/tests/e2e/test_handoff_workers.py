"""Hand-off RF-07 to RF-08 through the real graph (AC-12): no mocks between the two workers."""

from __future__ import annotations

import uuid
from typing import Any

import pytest

from app.contracts import DecisionResponse
from tests.e2e.conftest import E2E, scripted

pytestmark = pytest.mark.integration
SCENARIO1 = "Quero diminuir a parcela, consigo pagar 1200 por mes"


async def run_scenario1(stack_factory: Any) -> tuple[E2E, uuid.UUID, DecisionResponse]:
    e2e: E2E = await stack_factory(scripted("scenario1_happy.json"))
    session = uuid.uuid4()
    response = await e2e.post("cus-001", SCENARIO1, session=session)
    assert response.status_code == 200, response.text
    return e2e, session, DecisionResponse.model_validate(response.json())


async def test_context_facts_accepted_by_decision_worker(stack_factory: Any) -> None:
    e2e, session, decision = await run_scenario1(stack_factory)
    state = (await e2e.reload(session, "cus-001")).state
    names = {f.field for f in state.facts}
    assert {"monthly_payment_capacity", "renegotiation_objective", "conditions_version"} <= names
    # The Decision Worker accepted them: Go got a request built from those facts and no controlled
    # failure (CONTRACT_VIOLATION) replaced the response.
    (request,) = e2e.mcp.readiness_requests
    assert request.context_version == state.context_version
    assert decision.readiness.status.value == "READY"
    assert decision.errors == []


async def test_scenario1_reaches_simulation_success_through_the_graph(stack_factory: Any) -> None:
    e2e, _, decision = await run_scenario1(stack_factory)
    assert decision.simulation is not None and decision.simulation.status.value == "SUCCESS"
    assert e2e.mcp.calls == [
        "get_customer_context", "validate_decision_readiness", "simulate_renegotiation",
    ]
    assert decision.simulation.monthly_capacity_cents == 120_000


async def test_saved_state_is_the_input_of_the_decision(stack_factory: Any) -> None:
    e2e, session, decision = await run_scenario1(stack_factory)
    stored = await e2e.reload(session, "cus-001")
    assert stored.context_version == decision.context_version == decision.readiness.context_version
    ((sid, version, saved),) = e2e.sessions.decisions
    assert (sid, version) == (session, stored.context_version)
    assert saved == decision == stored.decision
