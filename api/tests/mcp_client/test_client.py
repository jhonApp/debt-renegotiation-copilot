"""Unit tests of the MCP client with a fake transport (no network)."""

import json
from typing import Any

import pytest

from app.contracts import (
    CustomerContextRequest,
    Objective,
    ReadinessRequest,
    SimulationRequest,
)
from app.errors import AppError, ErrorCode
from app.mcp_client import (
    CallContext,
    McpClient,
    RawToolResult,
    Role,
    TransportTimeout,
    TransportUnavailable,
)
from app.observability import InMemoryRunStore

CTX_CONTEXT = CallContext(trace_id="tr-1", session_id="s-1", manager_id="mgr-001", role=Role.CONTEXT)
CTX_DECISION = CallContext(trace_id="tr-2", session_id="s-1", manager_id="mgr-001", role=Role.DECISION)

SIMULATION = {
    "schema_version": "1", "status": "SUCCESS", "context_version": 3, "contract_id": "ctr-001",
    "objective": "REDUCE_INSTALLMENT", "conditions_version": "v1",
    "current_conditions_version": "v1", "balance_cents": 1800000, "monthly_capacity_cents": 120000,
    "scenarios": [], "errors": [],
}
SIM_REQ = SimulationRequest.model_validate({
    "customer_id": "cus-001", "context_version": 3, "contract_id": "ctr-001",
    "conditions_version": "v1", "objective": "REDUCE_INSTALLMENT", "monthly_capacity_cents": 120000,
})


class FakeTransport:
    """Scripted outcomes: each item is a RawToolResult or an exception to raise."""

    def __init__(self, *script: RawToolResult | Exception) -> None:
        self.script = list(script)
        self.calls: list[tuple[str, dict[str, Any], float]] = []

    async def call(self, tool: str, arguments: dict[str, Any], timeout_s: float) -> RawToolResult:
        self.calls.append((tool, arguments, timeout_s))
        outcome = self.script.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def ok(payload: dict[str, Any]) -> RawToolResult:
    return RawToolResult(is_error=False, text=json.dumps(payload))


def error(code: str, message: str = "boom") -> RawToolResult:
    body = {"error_code": code, "message": message, "trace_id": "tr-2"}
    return RawToolResult(is_error=True, text=json.dumps(body))


async def no_sleep(_: float) -> None:
    return None


def client(
    transport: FakeTransport, store: InMemoryRunStore | None = None, retries: int = 2
) -> McpClient:
    return McpClient(transport, timeout_s=3.0, max_retries=retries, observer=store, sleep=no_sleep)


async def test_disallowed_tool_raises_before_network() -> None:
    transport = FakeTransport()
    store = InMemoryRunStore()
    with pytest.raises(AppError) as info:
        await client(transport, store).simulate_renegotiation(CTX_CONTEXT, SIM_REQ)
    assert info.value.code is ErrorCode.TOOL_NOT_ALLOWED
    with pytest.raises(AppError) as info2:
        await client(transport, store).get_customer_context(
            CTX_DECISION, CustomerContextRequest(customer_id="cus-001")
        )
    assert info2.value.code is ErrorCode.TOOL_NOT_ALLOWED
    assert transport.calls == []  # no I/O at all
    event = (store.get_run("tr-1") or [])[0]
    assert event.event == "mcp.call" and event.status == "error"
    assert event.error_code == "TOOL_NOT_ALLOWED" and event.data["tool"] == "simulate_renegotiation"


async def test_invalid_arguments_raise_invalid_args_before_call() -> None:
    transport = FakeTransport()
    bad = SimulationRequest.model_construct(  # bypasses validation on purpose
        customer_id="cus 001", context_version=3, contract_id="ctr-001", conditions_version="v1",
        objective=Objective.REDUCE_INSTALLMENT, monthly_capacity_cents=-5,
    )
    with pytest.raises(AppError) as info:
        await client(transport).simulate_renegotiation(CTX_DECISION, bad)
    assert info.value.code is ErrorCode.INVALID_ARGS
    assert "cus 001" not in info.value.message and "-5" not in info.value.message
    assert "customer_id" in info.value.message and "monthly_capacity_cents" in info.value.message
    bad_ctx = CallContext(
        trace_id="bad trace", session_id="s-1", manager_id="mgr-001", role=Role.DECISION
    )
    with pytest.raises(AppError) as info2:
        await client(transport).simulate_renegotiation(bad_ctx, SIM_REQ)
    assert info2.value.code is ErrorCode.INVALID_ARGS
    assert transport.calls == []


async def test_ids_are_injected_from_call_context() -> None:
    transport = FakeTransport(ok(SIMULATION))
    result = await client(transport).simulate_renegotiation(CTX_DECISION, SIM_REQ)
    assert result.balance_cents == 1800000
    tool, args, timeout = transport.calls[0]
    assert tool == "simulate_renegotiation" and timeout == 3.0
    assert args["trace_id"] == "tr-2" and args["session_id"] == "s-1"
    assert args["manager_id"] == "mgr-001"
    assert args["customer_id"] == "cus-001" and args["monthly_capacity_cents"] == 120000
    assert args["objective"] == "REDUCE_INSTALLMENT"
    ready = FakeTransport(ok({
        "schema_version": "1", "status": "NOT_READY", "context_version": 1,
        "resolved_contract_id": None, "rules": [], "blockers": [], "errors": [],
    }))
    await client(ready).validate_decision_readiness(
        CTX_DECISION, ReadinessRequest(customer_id="cus-001", context_version=1)
    )
    sent = ready.calls[0][1]
    assert "contract_id" not in sent and "objective" not in sent  # None values are omitted
    assert sent["trace_id"] == "tr-2"


async def test_timeout_retries_are_bounded() -> None:
    transport = FakeTransport(TransportTimeout(), TransportTimeout(), TransportTimeout())
    store = InMemoryRunStore()
    with pytest.raises(AppError) as info:
        await client(transport, store, retries=2).simulate_renegotiation(CTX_DECISION, SIM_REQ)
    assert info.value.code is ErrorCode.MCP_TIMEOUT
    assert len(transport.calls) == 3  # first try + 2 retries
    statuses = [e.status for e in store.get_run("tr-2") or []]
    assert statuses == ["retry", "retry", "error"]
    none = FakeTransport(TransportTimeout())
    with pytest.raises(AppError):
        await client(none, retries=0).simulate_renegotiation(CTX_DECISION, SIM_REQ)
    assert len(none.calls) == 1
    recovers = FakeTransport(TransportTimeout(), ok(SIMULATION))
    result = await client(recovers).simulate_renegotiation(CTX_DECISION, SIM_REQ)
    assert result.status == "SUCCESS" and len(recovers.calls) == 2


async def test_connection_failure_retries_then_unavailable() -> None:
    transport = FakeTransport(*[TransportUnavailable() for _ in range(3)])
    with pytest.raises(AppError) as info:
        await client(transport).simulate_renegotiation(CTX_DECISION, SIM_REQ)
    assert info.value.code is ErrorCode.MCP_UNAVAILABLE
    assert len(transport.calls) == 3


async def test_domain_error_is_not_retried() -> None:
    transport = FakeTransport(error("NOT_AUTHORIZED"), ok(SIMULATION))
    with pytest.raises(AppError) as info:
        await client(transport).simulate_renegotiation(CTX_DECISION, SIM_REQ)
    assert info.value.code is ErrorCode.NOT_AUTHORIZED
    assert len(transport.calls) == 1


@pytest.mark.parametrize(
    "code", ["NOT_AUTHORIZED", "NOT_FOUND", "INVALID_ARGS", "STALE_CONTEXT", "INTERNAL"]
)
async def test_error_body_maps_to_typed_app_error(code: str) -> None:
    store = InMemoryRunStore()
    with pytest.raises(AppError) as info:
        await client(FakeTransport(error(code, "safe message")), store).simulate_renegotiation(
            CTX_DECISION, SIM_REQ
        )
    assert info.value.code.value == code and info.value.message == "safe message"
    assert info.value.trace_id == "tr-2"
    event = (store.get_run("tr-2") or [])[0]
    assert event.status == "error" and event.error_code == code
    with pytest.raises(AppError) as unknown:
        await client(FakeTransport(error("SOMETHING_NEW"))).simulate_renegotiation(
            CTX_DECISION, SIM_REQ
        )
    assert unknown.value.code is ErrorCode.INTERNAL


async def test_malformed_result_is_contract_violation() -> None:
    cases = [
        ok({**SIMULATION, "balance_cents": 1800000.5}),
        ok({**SIMULATION, "unexpected": 1}),
        ok({k: v for k, v in SIMULATION.items() if k != "status"}),
        RawToolResult(is_error=False, text="not json"),
        RawToolResult(is_error=True, text="not json either"),
    ]
    for raw in cases:
        with pytest.raises(AppError) as info:
            await client(FakeTransport(raw)).simulate_renegotiation(CTX_DECISION, SIM_REQ)
        assert info.value.code is ErrorCode.CONTRACT_VIOLATION
        assert "1800000.5" not in info.value.message


async def test_successful_call_emits_one_ok_event_without_amounts() -> None:
    store = InMemoryRunStore()
    await client(FakeTransport(ok(SIMULATION)), store).simulate_renegotiation(CTX_DECISION, SIM_REQ)
    events = store.get_run("tr-2") or []
    assert len(events) == 1
    event = events[0]
    assert (event.event, event.status, event.component) == ("mcp.call", "ok", "python")
    assert event.data == {"tool": "simulate_renegotiation", "retries": 0}
    assert event.customer_id == "cus-001" and event.manager_id == "mgr-001"
    assert "1800000" not in json.dumps(event.to_dict())
