"""The graph: two linear nodes, `GraphState` hand-off and error propagation (AC-10, AC-11)."""

from __future__ import annotations

import pytest

from app.contracts import MessageRequest
from app.errors import AppError, ErrorCode
from app.mcp_client import Role
from app.observability import InMemoryRunStore
from app.workflow import build_graph
from tests.http.fakes import SESSION, FakeContextRunner, FakeDecisionRunner

REQUEST = MessageRequest(session_id=SESSION, customer_id="cus-001", message="quero a parcela menor")


def initial() -> dict[str, object]:
    return {"request": REQUEST, "manager_id": "mgr-001", "trace_id": "t-1"}


def test_langgraph_is_importable() -> None:
    import langgraph.graph

    assert langgraph.graph.StateGraph is not None


async def test_graph_runs_context_then_decision_and_passes_state() -> None:
    log: list[str] = []
    context, decision = FakeContextRunner(log=log), FakeDecisionRunner(log=log)
    graph = build_graph(context, decision, InMemoryRunStore())
    final = await graph.ainvoke(initial())
    assert log == ["context", "decision"]
    assert final["decision"].session_id == SESSION
    # The record saved by node 1 is exactly what node 2 received.
    assert decision.calls[0][1] is final["record"]
    assert final["record"].context_version == 1


async def test_node_roles_are_context_then_decision() -> None:
    context, decision = FakeContextRunner(), FakeDecisionRunner()
    graph = build_graph(context, decision, InMemoryRunStore())
    await graph.ainvoke(initial())
    first, second = context.calls[0][0], decision.calls[0][0]
    assert (first.role, second.role) == (Role.CONTEXT, Role.DECISION)
    for ctx in (first, second):
        assert (ctx.trace_id, ctx.session_id, ctx.manager_id) == ("t-1", str(SESSION), "mgr-001")


async def test_app_error_in_node_ends_run_with_error_event() -> None:
    store = InMemoryRunStore()
    context = FakeContextRunner(error=AppError(ErrorCode.SESSION_CONFLICT, "x"))
    decision = FakeDecisionRunner()
    graph = build_graph(context, decision, store)
    with pytest.raises(AppError) as info:
        await graph.ainvoke(initial())
    assert info.value.code is ErrorCode.SESSION_CONFLICT
    assert decision.calls == []  # node 2 never ran
    events = store.get_run("t-1") or []
    assert [(e.event, e.status, e.error_code) for e in events] == [
        ("node.context_intelligence", "error", "SESSION_CONFLICT")
    ]


async def test_fallback_analysis_still_reaches_decision() -> None:
    """The graph is linear: whatever state node 1 saved goes to the Decision Worker."""
    context, decision = FakeContextRunner(), FakeDecisionRunner("ERROR")
    graph = build_graph(context, decision, InMemoryRunStore())
    final = await graph.ainvoke(initial())
    assert len(decision.calls) == 1
    assert final["decision"].readiness.status.value == "ERROR"

