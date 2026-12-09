"""AC-11: a turn run by the real runner, graph and both workers reaches the sink with the tree.

MCP transport, embeddings, sessions and the model are fakes; nothing between the runner and the
trace observer is mocked, so the event and bag contracts are exercised as production does.
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any
from uuid import UUID

from app.config import load_settings
from app.context import ContextWorker
from app.contracts import DecisionResponse, MessageRequest, ValidatedContextState
from app.decision import DecisionWorker
from app.llm import FakeLLMClient
from app.mcp_client import McpClient, RawToolResult
from app.observability import CompositeObserver, EventContext, InMemoryRunStore
from app.observability.langfuse_llm import LangfuseLLMClient
from app.observability.langfuse_trace import LangfuseTraceObserver, TurnRecorderSink
from app.observability.observer import timed_step
from app.observability.turn_trace import TurnRecord
from app.rag import RagService
from app.rag.models import RetrievedChunk
from app.workflow import WorkflowRunner, build_graph
from tests.context.fakes import DB, InMemoryRepository
from tests.context.states import NOW, SESSION_ID, customer_context, fixture_text, make_record
from tests.decision.fakes import InMemorySessionRepository
from tests.decision.states import blocker, readiness_result, simulation_result
from tests.observability.trace_support import FakeTraceSink

VALID = fixture_text("scenario1_valid.json")
MESSAGE = "Quero diminuir a parcela, consigo pagar 1200 por mes"
CHUNK_TEXT = "CHUNK-TEXT-SENTINEL historico do cliente"


class RoutingTransport:
    """Answers the three tools with contract-valid JSON; the readiness status is scripted."""

    def __init__(self, readiness: str = "READY") -> None:
        self.readiness = readiness
        self.calls: list[str] = []

    async def call(self, tool: str, arguments: dict[str, Any], timeout_s: float) -> RawToolResult:
        self.calls.append(tool)
        await asyncio.sleep(0.008)  # real steps last milliseconds; see the ADR-019 limit
        version = arguments.get("context_version", 1)
        if tool == "get_customer_context":
            body = customer_context().model_dump_json()
        elif tool == "validate_decision_readiness":
            blockers = [blocker("monthly_payment_capacity")] if self.readiness == "NOT_READY" else None
            body = readiness_result(self.readiness, blockers=blockers, version=version).model_dump_json()
        else:
            body = simulation_result(version=version).model_dump_json()
        return RawToolResult(is_error=False, text=body)


class SlowLLM(FakeLLMClient):
    async def complete(self, request):  # type: ignore[no-untyped-def]
        await asyncio.sleep(0.012)
        return await super().complete(request)


class FakeProvider:
    dimension = 384

    def embed(self, texts: Any) -> list[list[float]]:
        time.sleep(0.008)
        return [[0.1] * 384 for _ in texts]


class FakeKnowledge:
    async def search(self, customer_id: str, embedding: list[float], top_k: int) -> list[RetrievedChunk]:
        return [RetrievedChunk(
            doc_id="doc-1", doc_type="policy", customer_id=None, content=CHUNK_TEXT, score=0.91
        )]


class EmittingSessions(InMemoryRepository):
    """The session fake with the events the Postgres repository emits."""

    def __init__(self, observer: Any, **kwargs: Any) -> None:
        super().__init__(make_record(), **kwargs)
        self._observer = observer

    def _ctx(self, trace_id: str, customer: str, manager: str) -> EventContext:
        return EventContext(trace_id=trace_id, session_id=str(SESSION_ID), manager_id=manager,
                            customer_id=customer)

    async def load(self, session_id: UUID, customer_id: str, manager_id: str, *, trace_id: str = "-"):  # type: ignore[no-untyped-def]
        with timed_step(self._observer, self._ctx(trace_id, customer_id, manager_id),
                        "session.load", "session"):
            await asyncio.sleep(0.005)
            return await super().load(session_id, customer_id, manager_id, trace_id=trace_id)

    async def save(self, record, new_state: ValidatedContextState, *, trace_id: str = "-"):  # type: ignore[no-untyped-def]
        with timed_step(self._observer, self._ctx(trace_id, record.customer_id, record.manager_id),
                        "session.save", "session"):
            await asyncio.sleep(0.005)
            return await super().save(record, new_state, trace_id=trace_id)


class DecisionSessions(InMemorySessionRepository):
    def __init__(self, observer: Any) -> None:
        super().__init__()
        self._observer = observer

    async def save_decision(self, session_id: UUID, context_version: int, decision: DecisionResponse, *, trace_id: str = "-") -> None:
        with timed_step(self._observer, EventContext(trace_id=trace_id, session_id=str(session_id)),
                        "persist.decision", "session"):
            await asyncio.sleep(0.005)
            await super().save_decision(session_id, context_version, decision, trace_id=trace_id)


def build(
    readiness: str = "READY", *, payloads: bool = False, env: dict[str, str] | None = None
) -> tuple[WorkflowRunner, FakeTraceSink, RoutingTransport]:
    sink = FakeTraceSink()
    store = InMemoryRunStore()
    observer = CompositeObserver(store, LangfuseTraceObserver(sink, include_payloads=payloads))
    transport = RoutingTransport(readiness)
    mcp = McpClient(transport, max_retries=0, observer=observer)  # type: ignore[arg-type]
    rag = RagService(FakeProvider(), FakeKnowledge(), observer, 3)  # type: ignore[arg-type]
    llm = LangfuseLLMClient(SlowLLM(VALID), TurnRecorderSink(), include_text=payloads)
    settings = load_settings({"DATABASE_URL": DB, "LOG_PAYLOADS": str(payloads).lower(), **(env or {})})
    context = ContextWorker(EmittingSessions(observer), mcp, rag, llm, settings, observer, clock=lambda: NOW)  # type: ignore[arg-type]
    decision = DecisionWorker(mcp, DecisionSessions(observer), observer)  # type: ignore[arg-type]
    runner = WorkflowRunner(
        build_graph(context, decision, observer), observer, trace_turns=True, trace_payloads=payloads
    )
    return runner, sink, transport


REQUEST = MessageRequest(session_id=SESSION_ID, customer_id="cus-001", message=MESSAGE)


def names(turn: TurnRecord) -> set[str]:
    return {o.name for o in turn.observations}


def parent_name(turn: TurnRecord, name: str) -> str:
    by_id = {o.id: o.name for o in turn.observations}
    obs = next(o for o in turn.observations if o.name == name)
    return "manager_turn" if obs.parent_id == "root" else by_id[obs.parent_id]


async def test_real_workers_turn_reaches_the_sink_with_the_full_tree() -> None:
    runner, sink, transport = build("READY")
    response = await runner.run("mgr-001", "t-hand-1", REQUEST)
    assert response.readiness.status.value == "READY"
    assert transport.calls == [
        "get_customer_context", "validate_decision_readiness", "simulate_renegotiation"
    ]
    (turn,) = sink.turns
    assert {
        "node.context_intelligence", "session.load", "mcp.call get_customer_context",
        "rag.search", "context.validator", "guardrail.input", "analyzer", "llm.complete",
        "guardrail.output", "session.save", "node.decision", "readiness",
        "mcp.call validate_decision_readiness", "routing", "investigation", "simulation",
        "mcp.call simulate_renegotiation", "response.validation", "persist.decision",
    } - {"investigation"} <= names(turn)
    assert parent_name(turn, "llm.complete") == "analyzer"
    assert parent_name(turn, "analyzer") == "node.context_intelligence"
    assert parent_name(turn, "mcp.call validate_decision_readiness") == "readiness"
    assert parent_name(turn, "mcp.call simulate_renegotiation") == "simulation"
    assert parent_name(turn, "persist.decision") == "node.decision"
    assert len([o for o in turn.observations if o.type == "generation"]) == 1
    assert turn.session_id == str(SESSION_ID) and turn.output["readiness_status"] == "READY"
    assert turn.output["scenario_count"] == 2
    assert {s.name for s in turn.scores} == {"readiness_status", "tool_success", "analysis_accepted"}
    assert all(o.input is not None and o.output is not None for o in turn.observations)


async def test_not_ready_turn_has_investigation_and_no_simulation() -> None:
    runner, sink, transport = build("NOT_READY")
    response = await runner.run("mgr-001", "t-hand-2", REQUEST)
    assert response.readiness.status.value == "NOT_READY"
    assert "simulate_renegotiation" not in transport.calls
    (turn,) = sink.turns
    assert "investigation" in names(turn) and "simulation" not in names(turn)
    investigation = next(o for o in turn.observations if o.name == "investigation")
    assert investigation.output["topic_codes"] == ["monthly_payment_capacity"]
    assert turn.output["topic_codes"] == ["monthly_payment_capacity"]
    assert {s.name: s.value for s in turn.scores}["readiness_status"] == "NOT_READY"


async def test_payloads_on_carry_the_sanitized_request_and_never_chunk_text() -> None:
    runner, sink, _ = build("READY", payloads=True)
    await runner.run("mgr-001", "t-hand-3", REQUEST)
    (turn,) = sink.turns
    assert turn.input["manager_message"] == MESSAGE
    call = next(o for o in turn.observations if o.name == "mcp.call get_customer_context")
    assert call.input["request"]["customer_id"] != "cus-001"  # pseudonymized
    rag = next(o for o in turn.observations if o.name == "rag.search")
    assert rag.input["query"] and rag.output["doc_ids"] == ["doc-1"]
    assert CHUNK_TEXT not in json.dumps([o.input for o in turn.observations], default=str)
    assert CHUNK_TEXT not in json.dumps([o.output for o in turn.observations], default=str)


def test_recorded_fixture_replays_into_the_full_tree() -> None:
    """The live check replays this fixture: offline it must already build the whole tree."""
    from app.observability.langfuse_trace import LangfuseTraceObserver
    from tests.observability.trace_support import replay_fixture

    sink = FakeTraceSink()
    replay_fixture(
        LangfuseTraceObserver(sink, include_payloads=False), trace_id="tr-fixture",
        session_id=str(SESSION_ID),
    )
    (turn,) = sink.turns
    assert {"analyzer", "llm.complete", "readiness", "rule.R1", "simulation", "scenario.cond-A",
            "mcp.call simulate_renegotiation", "persist.decision"} <= names(turn)
    assert parent_name(turn, "llm.complete") == "analyzer"
    assert turn.session_id == str(SESSION_ID) and len(turn.scores) == 3
