import pytest

from app.contracts import (
    DecisionResponse,
    Fact,
    InvestigationTopic,
    ReadinessStatus,
    ResponseError,
)
from app.decision.investigation import build_topics
from app.decision.response import (
    HUMAN_REFERRAL,
    build_response,
    failure_response,
    human_referral_error,
    validate_response,
)
from tests.decision.states import (
    blocker,
    make_state,
    readiness_result,
    simulation_result,
)

STATE = make_state(extra_facts=[Fact(field="note", value="x", source="conversation")])


def ready_response() -> DecisionResponse:
    sim = simulation_result()
    return build_response(STATE, readiness_result("READY"), simulation=sim)


def not_ready_response() -> DecisionResponse:
    readiness = readiness_result(
        "NOT_READY", blockers=[blocker("monthly_payment_capacity"),
                               blocker("balance", "R2", type_="STALE_DATA",
                                       resolution="REFRESH_SYSTEM", detail=None)],
    )
    return build_response(STATE, readiness, topics=build_topics(readiness.blockers))


def test_ready_success_response_shape() -> None:
    response = ready_response()
    assert response.readiness.status is ReadinessStatus.READY and response.errors == []
    assert response.simulation is not None
    assert [s.fits_capacity for s in response.simulation.scenarios] == [False, True]
    assert response.investigation_topics == [] and response.pending_blockers == []
    assert validate_response(response, STATE, 4) == []


def test_not_ready_response_shape() -> None:
    response = not_ready_response()
    assert [t.code for t in response.investigation_topics] == ["monthly_payment_capacity"]
    assert [b.field for b in response.pending_blockers] == ["balance"]
    assert response.simulation is None and response.context_version == 4
    assert validate_response(response, STATE, 4) == []


def test_unsupported_has_referral_and_no_topics() -> None:
    response = build_response(
        STATE, readiness_result("UNSUPPORTED"), errors=[human_referral_error()]
    )
    assert response.investigation_topics == [] and response.simulation is None
    assert [e.code for e in response.errors] == [HUMAN_REFERRAL]
    assert validate_response(response, STATE, 4) == []


def test_failure_response_is_valid_and_has_synthetic_readiness() -> None:
    response = failure_response(STATE, "MCP_UNAVAILABLE")
    assert response.readiness.status is ReadinessStatus.ERROR
    (entry,) = response.readiness.errors
    assert (entry.rule_id, entry.code) == ("SYSTEM", "MCP_UNAVAILABLE")
    assert response.readiness.rules == [] and response.readiness.blockers == []
    assert response.readiness.resolved_contract_id is None
    assert response.errors == [ResponseError(code="MCP_UNAVAILABLE", message=entry.message)]
    assert response.investigation_topics == [] and response.simulation is None
    assert validate_response(response, STATE, 4) == []
    assert failure_response(STATE, "SOMETHING_NEW", context_version=9).context_version == 9


def test_evidence_is_copied_from_state() -> None:
    response = not_ready_response()
    assert response.evidence.facts == STATE.facts
    assert response.evidence.hypotheses == STATE.hypotheses
    assert response.evidence.conflicts == STATE.conflicts


def test_validation_rejects_each_violation() -> None:
    good = not_ready_response()
    topic = good.investigation_topics[0]
    bad_topic = InvestigationTopic(
        code="balance", title="t", description="d", question="q?", blocker_refs=["R2"]
    )
    unsupported = build_response(
        STATE, readiness_result("UNSUPPORTED"), errors=[human_referral_error()]
    )
    cases: dict[str, tuple[DecisionResponse, str]] = {
        # model_construct skips Pydantic on purpose: these are objects a bug could produce
        "RV1": (DecisionResponse.model_construct(
            **{**dict(ready_response()), "context_version": 99}), "RV1"),
        "RV2": (good.model_copy(update={"investigation_topics": [topic, bad_topic]}), "RV2"),
        "RV3": (good.model_copy(update={"pending_blockers": []}), "RV3"),
        "RV4": (unsupported.model_copy(update={"investigation_topics": [topic]}), "RV4"),
        "RV5": (unsupported.model_copy(update={"errors": []}), "RV5"),
        "RV6": (good.model_copy(update={"evidence": good.evidence.model_copy(
            update={"facts": []})}), "RV6"),
    }
    for rule, (response, expected) in cases.items():
        assert expected in validate_response(response, STATE, 4), rule
    assert "RV7" in validate_response(good, STATE, 5)
    assert "RV7" in validate_response(good, make_state(version=3), 4)


@pytest.mark.parametrize("version", [3, 5])
def test_simulation_with_other_version_is_rv1(version: int) -> None:
    response = ready_response()
    broken = DecisionResponse.model_construct(
        **{**dict(response), "simulation": simulation_result(version=version)}
    )
    assert "RV1" in validate_response(broken, STATE, 4)
