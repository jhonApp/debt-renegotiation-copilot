"""One run of the graph with its run-level events (spec Section 6)."""

from __future__ import annotations

import time
from typing import Any

from app.contracts import DecisionResponse, MessageRequest
from app.decision import route_for
from app.observability import (
    EventContext,
    Observer,
    TurnBag,
    current_turn_bag,
    make_event,
    reset_trace_context,
    set_trace_context,
)
from app.observability.turn_bag import reset_turn_bag, set_turn_bag
from app.workflow.state import GraphState


class WorkflowRunner:
    def __init__(
        self, graph: Any, observer: Observer, *, trace_turns: bool = False,
        trace_payloads: bool = False,
    ) -> None:
        self._graph = graph
        self._observer = observer
        self._trace_turns = trace_turns  # Langfuse step-level tracing (ADR-019)
        self._trace_payloads = trace_payloads

    async def run(
        self, manager_id: str, trace_id: str, request: MessageRequest
    ) -> DecisionResponse:
        """Run both nodes; an error is re-raised after `run.end` status=error."""
        ctx = EventContext(
            trace_id=trace_id, session_id=str(request.session_id), manager_id=manager_id,
            customer_id=request.customer_id,
        )
        token = set_trace_context(ctx)  # the optional adapters correlate the model call with it
        bag_token = set_turn_bag(self._new_bag(trace_id, request)) if self._trace_turns else None
        try:
            return await self._run(ctx, manager_id, trace_id, request)
        finally:
            if bag_token is not None:
                reset_turn_bag(bag_token)
            reset_trace_context(token)

    def _new_bag(self, trace_id: str, request: MessageRequest) -> TurnBag:
        return TurnBag(
            trace_id=trace_id, include_payloads=self._trace_payloads,
            message_chars=len(request.message),
            manager_message=request.message if self._trace_payloads else None,
        )

    async def _run(
        self, ctx: EventContext, manager_id: str, trace_id: str, request: MessageRequest
    ) -> DecisionResponse:
        self._observer.emit(make_event(ctx, "run.start", "run"))
        start = time.perf_counter()
        initial: GraphState = {"request": request, "manager_id": manager_id, "trace_id": trace_id}
        try:
            final: GraphState = await self._graph.ainvoke(initial)
            response = final["decision"]
        except Exception as exc:
            code = getattr(getattr(exc, "code", None), "value", None) or "INTERNAL"
            self._observer.emit(
                make_event(
                    ctx, "run.end", "run", "error", duration_ms=_ms(start), error_code=str(code)
                )
            )
            raise
        bag = current_turn_bag()
        if bag is not None:
            bag.response = response  # read by the trace builder at `run.end`
        simulation = response.simulation
        self._observer.emit(
            make_event(
                EventContext(
                    trace_id=trace_id, session_id=str(request.session_id),
                    context_version=response.context_version, manager_id=manager_id,
                    customer_id=request.customer_id,
                ),
                "run.end", "run", "ok", duration_ms=_ms(start),
                readiness_status=response.readiness.status.value,
                route=route_for(response.readiness.status).value,
                simulation_status=simulation.status.value if simulation is not None else None,
                error_count=len(response.errors),
            )
        )
        return response


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)
