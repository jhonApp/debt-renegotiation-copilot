"""The LangGraph graph: `START -> context_intelligence -> decision -> END` (ADR-001).

The conditional routing of HLD section 4 is the Decision Worker's `route_for`; the graph stays
linear so a saved `FALLBACK` analysis still gets its readiness from Go. Step events of the nodes
are emitted here, by our code, not by LangGraph callbacks.
"""

from __future__ import annotations

import time
from typing import Any, Protocol

from langgraph.graph import END, START, StateGraph

from app.contracts import DecisionResponse, MessageRequest
from app.mcp_client import CallContext, Role
from app.observability import EventContext, Observer, make_event
from app.session import SessionRecord
from app.workflow.state import GraphState

CONTEXT_NODE = "context_intelligence"
DECISION_NODE = "decision"


class ContextRunner(Protocol):  # satisfied by ContextWorker
    async def run(self, call_ctx: CallContext, request: MessageRequest) -> SessionRecord: ...


class DecisionRunner(Protocol):  # satisfied by DecisionWorker
    async def run(self, ctx: CallContext, record: SessionRecord) -> DecisionResponse: ...


def _elapsed_ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def _error_code(exc: BaseException) -> str:
    code = getattr(getattr(exc, "code", None), "value", None)
    return str(code) if code else "INTERNAL"


def build_graph(context: ContextRunner, decision: DecisionRunner, observer: Observer) -> Any:
    """Compile the graph over the two worker interfaces. Errors of a node propagate unchanged."""

    def emit(state: GraphState, node: str, start: float, error: BaseException | None) -> None:
        request = state["request"]
        record = state.get("record")
        ctx = EventContext(
            trace_id=state["trace_id"], session_id=str(request.session_id),
            context_version=record.context_version if record is not None else None,
            manager_id=state["manager_id"], customer_id=request.customer_id,
        )
        observer.emit(
            make_event(
                ctx, f"node.{node}", node, "ok" if error is None else "error",
                duration_ms=_elapsed_ms(start),
                error_code=None if error is None else _error_code(error),
            )
        )

    async def context_node(state: GraphState) -> dict[str, Any]:
        request = state["request"]
        call_ctx = CallContext(
            trace_id=state["trace_id"], session_id=str(request.session_id),
            manager_id=state["manager_id"], role=Role.CONTEXT,
        )
        start = time.perf_counter()
        try:
            record = await context.run(call_ctx, request)
        except Exception as exc:
            emit(state, CONTEXT_NODE, start, exc)
            raise
        emit({**state, "record": record}, CONTEXT_NODE, start, None)
        return {"record": record}

    async def decision_node(state: GraphState) -> dict[str, Any]:
        request = state["request"]
        call_ctx = CallContext(
            trace_id=state["trace_id"], session_id=str(request.session_id),
            manager_id=state["manager_id"], role=Role.DECISION,
        )
        start = time.perf_counter()
        try:
            response = await decision.run(call_ctx, state["record"])
        except Exception as exc:
            emit(state, DECISION_NODE, start, exc)
            raise
        emit(state, DECISION_NODE, start, None)
        return {"decision": response}

    builder: StateGraph[GraphState, Any, GraphState, GraphState] = StateGraph(GraphState)
    builder.add_node(CONTEXT_NODE, context_node)
    builder.add_node(DECISION_NODE, decision_node)
    builder.add_edge(START, CONTEXT_NODE)
    builder.add_edge(CONTEXT_NODE, DECISION_NODE)
    builder.add_edge(DECISION_NODE, END)
    return builder.compile()
