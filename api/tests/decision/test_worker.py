import json
from typing import Any

import pytest

from app.contracts import (
    DecisionResponse,
    ReadinessStatus,
    SimulationStatus,
    ValidatedContextState,
)
from app.decision import DecisionWorker
from app.errors import AppError, ErrorCode, SessionConflictError
from app.mcp_client import CallContext, McpClient, RawToolResult, Role
from app.session import SessionRecord
from tests.decision.fakes import FakeDecisionMcp, InMemorySessionRepository
from tests.decision.states import (
    SESSION_ID,
    blocker,
    make_state,
    readiness_result,
    simulation_result,
)

CTX = CallContext(trace_id="tr-w-1", session_id=str(SESSION_ID), manager_id="mgr-001",
                  role=Role.DECISION)


def record_for(state: ValidatedContextState | None = None, version: int = 4) -> SessionRecord:
    state = state or make_state(version=version)
    return SessionRecord(SESSION_ID, state.customer_id, "mgr-001", version, state)


def worker(
    mcp: FakeDecisionMcp, repo: InMemorySessionRepository | None = None
) -> tuple[DecisionWorker, InMemorySessionRepository]:
    repo = repo or InMemorySessionRepository()
    return DecisionWorker(mcp, repo), repo


async def test_ready_calls_readiness_then_simulation_in_order() -> None:
    mcp = FakeDecisionMcp(readiness_result("READY"), simulation_result())
    w, repo = worker(mcp)
    response = await w.run(CTX, record_for())
    assert mcp.calls == ["validate_decision_readiness", "simulate_renegotiation"]
    assert response.readiness.status is ReadinessStatus.READY and response.errors == []
    assert response.simulation is not None and len(response.simulation.scenarios) == 2
    sent = mcp.simulation_requests[0]
    assert (sent.contract_id, sent.conditions_version) == ("ctr-001", "v1")
    assert repo.saved[0][2] == response


async def test_not_ready_never_calls_simulation() -> None:
    readiness = readiness_result("NOT_READY", blockers=[blocker("monthly_payment_capacity")])
    mcp = FakeDecisionMcp(readiness)
    response = await worker(mcp)[0].run(CTX, record_for(make_state(capacity=None)))
    assert mcp.calls == ["validate_decision_readiness"]
    assert [t.code for t in response.investigation_topics] == ["monthly_payment_capacity"]
    assert response.simulation is None


@pytest.mark.parametrize("status", ["UNSUPPORTED", "ERROR"])
async def test_unsupported_and_error_never_call_simulation(status: str) -> None:
    mcp = FakeDecisionMcp(readiness_result(status))
    response = await worker(mcp)[0].run(CTX, record_for())
    assert mcp.calls == ["validate_decision_readiness"]
    assert response.simulation is None and response.investigation_topics == []
    assert response.readiness.status.value == status and response.errors
    if status == "UNSUPPORTED":
        assert [e.code for e in response.errors] == ["HUMAN_REFERRAL"]


@pytest.mark.parametrize(
    "code",
    [ErrorCode.MCP_TIMEOUT, ErrorCode.MCP_UNAVAILABLE, ErrorCode.NOT_AUTHORIZED,
     ErrorCode.NOT_FOUND, ErrorCode.INVALID_ARGS, ErrorCode.INTERNAL,
     ErrorCode.CONTRACT_VIOLATION, ErrorCode.TOOL_NOT_ALLOWED],
)
async def test_mcp_failure_returns_controlled_failure(code: ErrorCode) -> None:
    mcp = FakeDecisionMcp(AppError(code, "boom with 120000 inside"))
    w, repo = worker(mcp)
    response = await w.run(CTX, record_for())
    assert response.readiness.status is ReadinessStatus.ERROR
    assert response.readiness.errors[0].rule_id == "SYSTEM"
    assert [e.code for e in response.errors] == [code.value]
    assert "boom" not in response.model_dump_json()  # the cause text never reaches the response
    assert response.simulation is None and mcp.calls == ["validate_decision_readiness"]
    assert len(repo.saved) == 1  # a controlled failure is persisted too


async def test_simulation_mcp_failure_keeps_readiness_and_reports_error() -> None:
    ready = readiness_result("READY")
    mcp = FakeDecisionMcp(ready, AppError(ErrorCode.MCP_TIMEOUT, "slow"))
    response = await worker(mcp)[0].run(CTX, record_for())
    assert response.readiness == ready and response.simulation is None
    assert [e.code for e in response.errors] == ["MCP_TIMEOUT"]


async def test_simulation_result_mismatch_is_controlled_failure() -> None:
    mcp = FakeDecisionMcp(readiness_result("READY"), simulation_result(conditions="v9"))
    response = await worker(mcp)[0].run(CTX, record_for())
    assert response.readiness.status is ReadinessStatus.ERROR and response.simulation is None
    assert [e.code for e in response.errors] == ["CONTRACT_VIOLATION"]


async def test_ready_without_required_fact_is_controlled_failure() -> None:
    mcp = FakeDecisionMcp(readiness_result("READY"))
    response = await worker(mcp)[0].run(CTX, record_for(make_state(conditions=None)))
    assert mcp.calls == ["validate_decision_readiness"]  # no simulation call was attempted
    assert [e.code for e in response.errors] == ["CONTRACT_VIOLATION"]


async def test_non_success_simulation_is_passed_on_with_error() -> None:
    mcp = FakeDecisionMcp(readiness_result("READY"), simulation_result("STALE_CONTEXT"))
    response = await worker(mcp)[0].run(CTX, record_for())
    assert response.simulation is not None
    assert response.simulation.status is SimulationStatus.STALE_CONTEXT
    assert [e.code for e in response.errors] == ["STALE_CONTEXT"]
    assert response.readiness.status is ReadinessStatus.READY


async def test_second_run_calls_mcp_again() -> None:
    refresh = blocker("balance", "R2", type_="STALE_DATA", resolution="REFRESH_SYSTEM", detail=None)
    mcp = FakeDecisionMcp(readiness_result("NOT_READY", blockers=[refresh]))
    w, repo = worker(mcp)
    first = await w.run(CTX, record_for())
    second = await w.run(CTX, record_for())
    assert mcp.calls == ["validate_decision_readiness"] * 2
    assert first.investigation_topics == [] and first.pending_blockers == [refresh]
    assert second == first and len(repo.saved) == 2


async def test_decision_saved_before_return_with_state_version() -> None:
    mcp = FakeDecisionMcp(readiness_result("READY", version=7), simulation_result(version=7))
    w, repo = worker(mcp)
    response = await w.run(CTX, record_for(make_state(version=7), version=7))
    session_id, version, saved = repo.saved[0]
    assert (session_id, version) == (SESSION_ID, 7) and saved is response
    assert response.context_version == 7


async def test_session_conflict_propagates_and_returns_nothing() -> None:
    mcp = FakeDecisionMcp(readiness_result("READY"), simulation_result())
    w, repo = worker(mcp, InMemorySessionRepository(conflict=True))
    with pytest.raises(SessionConflictError):
        await w.run(CTX, record_for())
    assert repo.saved == [] and repo.log == ["save_decision"]


async def test_invalid_response_after_build_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    mcp = FakeDecisionMcp(readiness_result("READY"), simulation_result())
    monkeypatch.setattr("app.decision.worker.validate_response", lambda *a, **k: ["RV6"])
    response = await worker(mcp)[0].run(CTX, record_for())
    assert response.readiness.status is ReadinessStatus.ERROR and response.simulation is None
    assert [e.code for e in response.errors] == ["CONTRACT_VIOLATION"]


async def test_contract_rejected_parts_fall_back() -> None:
    """Readiness for another version makes the contract itself reject the response (RV1)."""
    mcp = FakeDecisionMcp(readiness_result("NOT_READY", version=3))
    response = await worker(mcp)[0].run(CTX, record_for())
    assert [e.code for e in response.errors] == ["CONTRACT_VIOLATION"]
    assert response.context_version == 4


async def test_state_version_mismatch_is_controlled_failure() -> None:
    mcp = FakeDecisionMcp(readiness_result("READY"))
    record = SessionRecord(SESSION_ID, "cus-001", "mgr-001", 5, make_state(version=4))
    response = await worker(mcp)[0].run(CTX, record)
    assert mcp.calls == [] and response.context_version == 5
    assert [e.code for e in response.errors] == ["CONTRACT_VIOLATION"]


class RecordingTransport:
    def __init__(self, replies: dict[str, Any]) -> None:
        self.replies = replies
        self.tools: list[str] = []

    async def call(self, tool: str, arguments: dict[str, Any], timeout_s: float) -> RawToolResult:
        self.tools.append(tool)
        return RawToolResult(is_error=False, text=json.dumps(self.replies[tool]))


async def test_only_decision_tools_are_called() -> None:
    transport = RecordingTransport({
        "validate_decision_readiness": readiness_result("READY").model_dump(mode="json"),
        "simulate_renegotiation": simulation_result().model_dump(mode="json"),
    })
    client = McpClient(transport, max_retries=0)
    repo = InMemorySessionRepository()
    response = await DecisionWorker(client, repo).run(CTX, record_for())
    assert transport.tools == ["validate_decision_readiness", "simulate_renegotiation"]
    assert response.simulation is not None
    # A wrong role is refused by the client's allowlist and becomes a controlled failure.
    context_role = CallContext(CTX.trace_id, CTX.session_id, CTX.manager_id, Role.CONTEXT)
    denied = await DecisionWorker(client, repo).run(context_role, record_for())
    assert transport.tools == ["validate_decision_readiness", "simulate_renegotiation"]
    assert [e.code for e in denied.errors] == ["TOOL_NOT_ALLOWED"]
    assert isinstance(denied, DecisionResponse)
