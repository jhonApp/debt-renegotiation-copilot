import json

from app.contracts import ReadinessStatus
from app.decision import DecisionWorker
from app.errors import AppError, ErrorCode
from app.mcp_client import CallContext, Role
from app.observability import InMemoryRunStore
from app.session import SessionRecord
from tests.decision.fakes import FakeDecisionMcp, InMemorySessionRepository
from tests.decision.states import (
    SESSION_ID,
    blocker,
    make_state,
    readiness_result,
    simulation_result,
)

CTX = CallContext(trace_id="tr-e-1", session_id=str(SESSION_ID), manager_id="mgr-001",
                  role=Role.DECISION)
RUN_EVENTS = ["readiness.result", "routing.decision", "simulation.result", "response.validation"]


async def run(mcp: FakeDecisionMcp, store: InMemoryRunStore, state=None):  # type: ignore[no-untyped-def]
    state = state or make_state()
    record = SessionRecord(SESSION_ID, state.customer_id, "mgr-001", 4, state)
    return await DecisionWorker(mcp, InMemorySessionRepository(), store).run(CTX, record)


async def test_run_emits_events_with_one_trace_id() -> None:
    store = InMemoryRunStore()
    await run(FakeDecisionMcp(readiness_result("READY"), simulation_result()), store)
    events = store.get_run("tr-e-1") or []
    assert [e.event for e in events] == RUN_EVENTS
    assert len(store) == 1
    for e in events:
        assert (e.component, e.session_id, e.context_version) == ("python", str(SESSION_ID), 4)
        assert (e.manager_id, e.customer_id, e.step) == ("mgr-001", "cus-001", e.event.split(".")[0])
        assert e.status == "ok"
    readiness, routing, simulation, validation = (e.data for e in events)
    assert readiness["status"] == "READY" and readiness["resolved_contract"] is True
    assert (readiness["conflicts_sent"], readiness["conflicts_dropped"]) == (0, 0)
    assert routing == {"route": "SIMULATE", "readiness_status": "READY"}
    assert simulation == {"status": "SUCCESS", "scenario_count": 2, "fits_capacity": [False, True],
                          "conditions_version": "v1", "stale": False}
    assert validation == {"valid": True, "violated_rules": []}


async def test_events_carry_no_content_or_amounts() -> None:
    store = InMemoryRunStore()
    await run(FakeDecisionMcp(readiness_result("READY"), simulation_result()), store)
    text = json.dumps([e.to_dict() for e in store.all_events()])
    for amount in ("120000", "165000", "97500", "1980000", "1800000"):
        assert amount not in text
    assert "dropped_keys" not in text
    for forbidden in ("Quanto", "pergunta", "message"):
        assert forbidden not in text


async def test_investigation_event_counts() -> None:
    store = InMemoryRunStore()
    blockers = [
        blocker("monthly_payment_capacity", "R5"), blocker("monthly_payment_capacity", "R7"),
        blocker("shoe_size", "R9"),
        blocker("balance", "R2", type_="STALE_DATA", resolution="REFRESH_SYSTEM", detail=None),
    ]
    mcp = FakeDecisionMcp(readiness_result("NOT_READY", blockers=blockers))
    await run(mcp, store)
    events = {e.event: e for e in store.get_run("tr-e-1") or []}
    assert list(events) == ["readiness.result", "routing.decision", "investigation.result",
                            "response.validation"]
    assert events["investigation.result"].data == {
        "topic_codes": ["monthly_payment_capacity"], "duplicates_removed": 1,
        "unknown_blockers": 1, "pending_blockers": 2,
    }
    ready = events["readiness.result"].data
    assert ready["blocker_fields"] == ["monthly_payment_capacity", "monthly_payment_capacity",
                                       "shoe_size", "balance"]
    assert ready["resolutions"] == {"ASK_CUSTOMER": 3, "REFRESH_SYSTEM": 1}
    assert events["routing.decision"].data["route"] == "INVESTIGATE"


async def test_validation_failure_event(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    store = InMemoryRunStore()
    monkeypatch.setattr("app.decision.worker.validate_response", lambda *a, **k: ["RV3", "RV6"])
    response = await run(FakeDecisionMcp(readiness_result("READY"), simulation_result()), store)
    assert response.readiness.status is ReadinessStatus.ERROR
    last = (store.get_run("tr-e-1") or [])[-1]
    assert last.event == "response.validation" and last.status == "error"
    assert last.data == {"valid": False, "violated_rules": ["RV3", "RV6"]}


async def test_failed_calls_emit_error_events_with_code() -> None:
    store = InMemoryRunStore()
    await run(FakeDecisionMcp(AppError(ErrorCode.MCP_UNAVAILABLE, "down")), store)
    first = (store.get_run("tr-e-1") or [])[0]
    assert (first.event, first.status, first.error_code) == (
        "readiness.result", "error", "MCP_UNAVAILABLE")
    store = InMemoryRunStore()
    mcp = FakeDecisionMcp(readiness_result("READY"), AppError(ErrorCode.MCP_TIMEOUT, "slow"))
    await run(mcp, store)
    sim = [e for e in store.get_run("tr-e-1") or [] if e.event == "simulation.result"][0]
    assert (sim.status, sim.error_code) == ("error", "MCP_TIMEOUT")
