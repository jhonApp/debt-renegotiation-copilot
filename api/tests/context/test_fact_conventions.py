"""Provider side of the RF-08 fact conventions (RF-08 spec Section 6): literal names and types."""

import json

from pydantic import TypeAdapter

from app.contracts import ReadinessRequest, ValidatedContextState
from app.contracts.common import Id, VersionTag
from tests.context.fakes import Rig
from tests.context.states import fixture_text

VALID = fixture_text("scenario1_valid.json")
CONTRACT = json.dumps({
    "intent": {"type": "REDUCE_INSTALLMENT", "evidence_refs": ["msg-1"]},
    "facts": [
        {"field": "monthly_payment_capacity", "value": 120000, "evidence_refs": ["msg-1"]},
        {"field": "contract_id", "value": "ctr-001", "evidence_refs": ["msg-1"]},
    ],
})
MESSAGE = "Quero diminuir a parcela do contrato ctr-001, consigo pagar 1200 por mes"


async def produce(output: str = VALID, message: str | None = None) -> ValidatedContextState:
    from app.llm import FakeLLMClient

    rig = Rig(FakeLLMClient(output))
    saved = await (rig.run(message) if message else rig.run())
    return saved.state


def one(state: ValidatedContextState, name: str):  # type: ignore[no-untyped-def]
    (fact,) = [f for f in state.facts if f.field == name]
    return fact


async def test_capacity_fact_is_positive_confirmed_cents() -> None:
    fact = one(await produce(), "monthly_payment_capacity")
    assert isinstance(fact.value, int) and not isinstance(fact.value, bool) and fact.value > 0
    assert fact.confirmed is True and fact.source == "conversation" and fact.ref == "msg-1"


async def test_objective_fact_is_confirmed_with_intent_value() -> None:
    state = await produce()
    fact = one(state, "renegotiation_objective")
    assert state.intent is not None and fact.value == state.intent.type.value
    assert fact.confirmed is True and fact.source == "conversation"


async def test_conditions_version_fact_is_mcp_version_tag() -> None:
    fact = one(await produce(), "conditions_version")
    assert fact.source == "mcp" and fact.confirmed is True
    assert TypeAdapter(VersionTag).validate_python(fact.value) == "v1"


async def test_contract_id_fact_is_optional_and_an_id() -> None:
    assert [f for f in (await produce()).facts if f.field == "contract_id"] == []  # absent
    state = await produce(CONTRACT, MESSAGE)
    fact = one(state, "contract_id")
    assert TypeAdapter(Id).validate_python(fact.value) == "ctr-001"
    assert fact.source == "conversation" and fact.confirmed is True


async def test_state_roundtrips_through_the_contract() -> None:
    state = await produce(CONTRACT, MESSAGE)
    again = ValidatedContextState.model_validate(json.loads(json.dumps(state.model_dump(mode="json"))))
    assert again == state
    # the literal fields RF-08 reads build a valid readiness request
    request = ReadinessRequest.model_validate({
        "customer_id": state.customer_id, "context_version": state.context_version,
        "contract_id": one(state, "contract_id").value,
        "conditions_version": one(state, "conditions_version").value,
        "objective": state.intent.type.value if state.intent else None,
        "objective_confirmed": one(state, "renegotiation_objective").confirmed,
        "monthly_capacity_cents": one(state, "monthly_payment_capacity").value,
        "capacity_confirmed": one(state, "monthly_payment_capacity").confirmed,
        "conflicts": [{"field": c.field, "blocking": c.blocking} for c in state.conflicts],
    })
    assert request.monthly_capacity_cents == 120000 and request.capacity_confirmed
