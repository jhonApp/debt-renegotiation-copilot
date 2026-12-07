import json
import os
import uuid
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.contracts import (
    AnalysisOutput,
    DecisionResponse,
    MessageRequest,
    ReadinessRequest,
    ReadinessResult,
    SimulationRequest,
    SimulationResult,
    ValidatedContextState,
    empty_state,
)
from app.contracts.state import Fact

SNAPSHOTS = Path(__file__).parent / "snapshots"
SID = "5b1c6f6e-0c1e-4a3a-9a52-2f2b1a9a0001"


def readiness(status: str = "READY", version: int = 4) -> dict[str, Any]:
    return {
        "schema_version": "1", "status": status, "context_version": version,
        "resolved_contract_id": "ctr-001", "rules": [], "blockers": [], "errors": [],
    }


def simulation(version: int = 4) -> dict[str, Any]:
    return {
        "schema_version": "1", "status": "SUCCESS", "context_version": version,
        "contract_id": "ctr-001", "objective": "REDUCE_INSTALLMENT", "conditions_version": "v1",
        "current_conditions_version": "v1", "balance_cents": 1800000,
        "monthly_capacity_cents": 120000, "scenarios": [], "errors": [],
    }


def decision(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema_version": "1", "session_id": SID, "context_version": 4,
        "readiness": readiness(), "simulation": None,
    }
    base.update(over)
    return base


def test_message_request_limits() -> None:
    ok = {"session_id": SID, "customer_id": "cus-001", "message": "Quero diminuir a parcela."}
    assert MessageRequest.model_validate(ok).schema_version == "1"
    assert MessageRequest.model_validate({**ok, "message": "x" * 4000})
    for bad in (
        {**ok, "message": ""},
        {**ok, "message": "x" * 4001},
        {**ok, "customer_id": "cus 001"},
        {**ok, "customer_id": ""},
        {**ok, "customer_id": "a" * 65},
        {**ok, "session_id": "not-a-uuid"},
        {**ok, "schema_version": "2"},
        {**ok, "extra": 1},
    ):
        with pytest.raises(ValidationError):
            MessageRequest.model_validate(bad)


def test_models_are_frozen() -> None:
    state = empty_state(uuid.UUID(SID), "cus-001")
    with pytest.raises(ValidationError):
        state.context_version = 9  # type: ignore[misc]
    msg = MessageRequest.model_validate(
        {"session_id": SID, "customer_id": "cus-001", "message": "oi"}
    )
    with pytest.raises(ValidationError):
        msg.message = "outro"  # type: ignore[misc]
    result = SimulationResult.model_validate(simulation())
    with pytest.raises(ValidationError):
        result.balance_cents = 1  # type: ignore[misc]


def test_money_fields_reject_floats_and_bools() -> None:
    for bad in (1200.5, 1200.0, True, "1200"):
        with pytest.raises(ValidationError):
            SimulationResult.model_validate({**simulation(), "balance_cents": bad})
        with pytest.raises(ValidationError):
            ReadinessRequest.model_validate(
                {"customer_id": "cus-001", "context_version": 1, "monthly_capacity_cents": bad}
            )
    for bad in (0, -1, 9_007_199_254_740_992):
        with pytest.raises(ValidationError):
            SimulationRequest.model_validate({
                "customer_id": "cus-001", "context_version": 1, "contract_id": "ctr-001",
                "conditions_version": "v1", "objective": "REDUCE_INSTALLMENT",
                "monthly_capacity_cents": bad,
            })
    with pytest.raises(ValidationError):
        Fact.model_validate({"field": "monthly_payment_capacity", "value": 1200.0, "source": "x"})
    assert Fact.model_validate({"field": "f", "value": 120000, "source": "x"}).value == 120000
    assert Fact.model_validate({"field": "f", "value": True, "source": "x"}).value is True


def test_analysis_output_requires_evidence_refs() -> None:
    good = {
        "intent": {"type": "REDUCE_INSTALLMENT", "evidence_refs": ["msg-1"]},
        "facts": [{"field": "monthly_payment_capacity", "value": 120000, "evidence_refs": ["msg-1"]}],
        "hypotheses": [{"statement": "prefers a longer term", "evidence_refs": ["msg-1"]}],
        "conflicts": [],
    }
    assert AnalysisOutput.model_validate(good).facts[0].value == 120000
    nullable = {**good, "facts": [{"field": "monthly_payment_capacity", "value": None,
                                   "evidence_refs": ["msg-1"]}]}
    assert AnalysisOutput.model_validate(nullable).facts[0].value is None
    for bad in (
        {**good, "facts": [{"field": "f", "value": 1, "evidence_refs": []}]},
        {**good, "facts": [{"field": "f", "value": 1}]},
        {**good, "hypotheses": [{"statement": "s", "evidence_refs": []}]},
        {**good, "intent": {"type": "REDUCE_INSTALLMENT", "evidence_refs": []}},
        {**good, "unknown_field": 1},
    ):
        with pytest.raises(ValidationError):
            AnalysisOutput.model_validate(bad)


def test_decision_response_simulation_requires_ready() -> None:
    assert DecisionResponse.model_validate(decision(simulation=simulation())).simulation
    for status in ("NOT_READY", "ERROR", "UNSUPPORTED"):
        with pytest.raises(ValidationError):
            DecisionResponse.model_validate(
                decision(readiness=readiness(status), simulation=simulation())
            )
        assert DecisionResponse.model_validate(decision(readiness=readiness(status))).simulation is None


def test_decision_response_versions_must_match() -> None:
    with pytest.raises(ValidationError):
        DecisionResponse.model_validate(decision(readiness=readiness(version=3)))
    with pytest.raises(ValidationError):
        DecisionResponse.model_validate(decision(simulation=simulation(version=3)))
    with pytest.raises(ValidationError):
        DecisionResponse.model_validate(decision(context_version=-1, readiness=readiness(version=-1)))


def test_state_roundtrip_is_json_safe() -> None:
    state = ValidatedContextState.model_validate({
        "schema_version": "1", "session_id": SID, "customer_id": "cus-001", "context_version": 3,
        "intent": {"type": "REDUCE_INSTALLMENT", "evidence_refs": ["msg-1"]},
        "facts": [{"field": "monthly_payment_capacity", "value": 120000, "source": "conversation",
                   "as_of": "2026-12-07T12:00:00Z", "ref": "msg-1", "confirmed": True}],
        "conflicts": [{"field": "declared_monthly_income", "sources": ["conversation", "mcp"],
                       "blocking": True}],
        "gaps": [{"field": "renegotiation_objective"}],
        "sources": {"mcp_as_of": "2026-12-07T11:00:00Z", "rag_doc_ids": ["doc-004"]},
        "analysis_status": "OK",
    })
    dumped = json.loads(json.dumps(state.model_dump(mode="json")))
    assert ValidatedContextState.model_validate(dumped) == state
    assert empty_state(uuid.UUID(SID), "cus-001").context_version == 0


def test_readiness_result_parses_blockers_without_detail() -> None:
    result = ReadinessResult.model_validate({
        **readiness("NOT_READY"),
        "blockers": [{"rule_id": None, "field": "x", "type": "UNKNOWN", "resolution": "HUMAN_REVIEW"}],
    })
    assert result.blockers[0].detail is None and result.blockers[0].rule_id is None


def test_contract_json_schema_snapshots() -> None:
    contracts = {
        "message_request": MessageRequest,
        "decision_response": DecisionResponse,
        "validated_context_state": ValidatedContextState,
        "analysis_output": AnalysisOutput,
    }
    update = os.environ.get("CONTRACT_SNAPSHOT_UPDATE") == "1"
    for name, model in contracts.items():
        path = SNAPSHOTS / f"{name}.schema.json"
        current = json.dumps(model.model_json_schema(), indent=2, sort_keys=True) + "\n"
        if update:
            path.write_text(current, encoding="utf-8", newline="\n")
        assert path.exists(), f"missing snapshot {path.name}: run with CONTRACT_SNAPSHOT_UPDATE=1"
        assert path.read_text(encoding="utf-8") == current, (
            f"{name} contract changed: review it, then regenerate with CONTRACT_SNAPSHOT_UPDATE=1"
        )
