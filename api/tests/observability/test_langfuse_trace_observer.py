"""RF-16 adapter tests: flag off, wiring, ids and tags, generation capture, concurrency."""

from __future__ import annotations

import asyncio
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from app.contracts import MessageRequest
from app.errors import AppError, ErrorCode
from app.llm import FakeLLMClient
from app.llm.models import LLMRequest
from app.observability import (
    CompositeObserver,
    InMemoryRunStore,
    NullObserver,
    current_turn_bag,
    otel_trace_id,
    pseudonym,
)
from app.observability.langfuse_llm import LangfuseLLMClient
from app.observability.langfuse_trace import LangfuseTraceObserver, TurnRecorderSink
from app.observability.turn_bag import TurnBag, reset_turn_bag, set_turn_bag
from app.workflow import WorkflowRunner, build_graph
from tests.http.fakes import SESSION, FakeContextRunner, FakeDecisionRunner
from tests.observability.trace_support import FakeTraceSink

ROOT = Path(__file__).resolve().parents[3]
REQ = LLMRequest(system="s", user="u", response_schema={"type": "object"})
REQUEST = MessageRequest(session_id=SESSION, customer_id="cus-001", message="texto do gerente")


def traced_runner(
    sink: FakeTraceSink, *, payloads: bool = False, context: FakeContextRunner | None = None,
    decision: FakeDecisionRunner | None = None,
) -> tuple[WorkflowRunner, InMemoryRunStore]:
    store = InMemoryRunStore()
    observer = CompositeObserver(store, LangfuseTraceObserver(sink, include_payloads=payloads))
    graph = build_graph(context or FakeContextRunner(), decision or FakeDecisionRunner(), observer)
    return WorkflowRunner(graph, observer, trace_turns=True, trace_payloads=payloads), store


def test_flag_off_builds_nothing_and_imports_nothing() -> None:
    code = (
        "import asyncio, sys\n"
        "from app.config import load_settings\n"
        "from app.contracts import MessageRequest\n"
        "from app.llm import FakeLLMClient\n"
        "from app.observability import InMemoryRunStore, NullObserver, build_observer, "
        "current_turn_bag, wrap_llm\n"
        "from app.workflow import WorkflowRunner, build_graph\n"
        "from tests.http.fakes import SESSION, FakeContextRunner, FakeDecisionRunner\n"
        "s = load_settings({'DATABASE_URL': 'postgresql://u:p@h/d'})\n"
        "o, c = NullObserver(), FakeLLMClient('x')\n"
        "assert build_observer(s, o) is o and wrap_llm(s, c) is c\n"
        "store = InMemoryRunStore()\n"
        "seen = []\n"
        "class Spy(FakeContextRunner):\n"
        "    async def run(self, call_ctx, request):\n"
        "        seen.append(current_turn_bag())\n"
        "        return await super().run(call_ctx, request)\n"
        "runner = WorkflowRunner(build_graph(Spy(), FakeDecisionRunner(), store), store)\n"
        "asyncio.run(runner.run('mgr-001', 't-1', MessageRequest(session_id=SESSION, "
        "customer_id='cus-001', message='m')))\n"
        "assert seen == [None]\n"
        "mine = ('app.observability.langfuse_trace', 'app.observability.turn_trace')\n"
        "bad = [m for m in sys.modules if m.split('.')[0] == 'langfuse' or m in mine]\n"
        "assert not bad, bad\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT / "api", capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr


async def test_one_trace_per_turn_with_ids_session_and_tags() -> None:
    sink = FakeTraceSink()
    runner, _ = traced_runner(sink)
    await runner.run("mgr-001", "t-1", REQUEST)
    (turn,) = sink.turns
    assert turn.name == "manager_turn"
    assert turn.trace_id == f"{otel_trace_id('t-1'):032x}"
    assert turn.session_id == str(SESSION)
    assert turn.user_id == pseudonym("mgr-001")
    assert turn.metadata["app_trace_id"] == "t-1"
    assert turn.metadata["customer"] == pseudonym("cus-001")
    assert "app:debt-renegotiation-copilot" in turn.tags
    assert turn.input["message_chars"] == len(REQUEST.message)
    assert turn.output["status"] == "ok" and turn.output["readiness_status"] == "READY"
    assert {o.name for o in turn.observations} >= {"node.context_intelligence", "node.decision"}
    assert current_turn_bag() is None  # the bag is dropped with the run


async def test_node_error_is_traced_and_reraised() -> None:
    sink = FakeTraceSink()
    error = AppError(ErrorCode.MCP_TIMEOUT, "secret detail")
    runner, store = traced_runner(sink, context=FakeContextRunner(error=error))
    with pytest.raises(AppError) as raised:
        await runner.run("mgr-001", "t-1", REQUEST)
    assert raised.value is error
    (turn,) = sink.turns
    assert (turn.level, turn.status_message) == ("ERROR", "MCP_TIMEOUT")
    node = next(o for o in turn.observations if o.name == "node.context_intelligence")
    assert (node.level, node.status_message) == ("ERROR", "MCP_TIMEOUT")
    assert {s.name: s.value for s in turn.scores}["readiness_status"] == "ERROR"
    assert [e.event for e in store.get_run("t-1") or []][-1] == "run.end"


async def test_recorder_sink_makes_no_sdk_call() -> None:
    bag = TurnBag(trace_id="t-1")
    token = set_turn_bag(bag)
    try:
        client = LangfuseLLMClient(FakeLLMClient("answer"), TurnRecorderSink(), include_text=False)
        await client.complete(REQ)
    finally:
        reset_turn_bag(token)
    (generation, _) = bag.generations[0]
    assert generation.name == "llm.complete" and generation.input_text is None
    # outside a turn, with no fallback, the call still succeeds and nothing is recorded
    plain = LangfuseLLMClient(FakeLLMClient("answer"), TurnRecorderSink(), include_text=False)
    assert (await plain.complete(REQ)).text == "answer"


async def test_recorder_sink_falls_back_outside_a_turn() -> None:
    seen: list[str] = []

    class Loose:
        def record(self, generation):  # type: ignore[no-untyped-def]
            seen.append(generation.name)

        def flush(self, timeout_s: float) -> None:
            seen.append("flush")

    sink = TurnRecorderSink(lambda: Loose())
    client = LangfuseLLMClient(FakeLLMClient("answer"), sink, include_text=False)
    await client.complete(REQ)
    client.flush(1.0)
    assert seen == ["llm.complete", "flush"]


async def test_concurrent_turns_do_not_mix() -> None:
    sink = FakeTraceSink()
    runner, _ = traced_runner(sink)
    await asyncio.gather(*(
        runner.run("mgr-001", f"t-{i}", MessageRequest(
            session_id=SESSION, customer_id="cus-001", message="m" * (i + 1)
        )) for i in range(6)
    ))
    assert len(sink.turns) == 6
    by_app_id = {t.metadata["app_trace_id"]: t for t in sink.turns}
    assert set(by_app_id) == {f"t-{i}" for i in range(6)}
    for i in range(6):
        turn = by_app_id[f"t-{i}"]
        assert turn.input["message_chars"] == i + 1
        assert turn.trace_id == f"{otel_trace_id(f't-{i}'):032x}"
        assert len([o for o in turn.observations if o.name == "node.decision"]) == 1


def test_the_observer_ignores_events_without_a_bag() -> None:
    from tests.observability.trace_support import ev

    sink = FakeTraceSink()
    LangfuseTraceObserver(sink, include_payloads=False).emit(ev("run.end", "run", 5, 5))
    assert sink.turns == []
    NullObserver().emit(ev("run.end", "run", 5, 5))


def test_real_sink_builds_retroactive_spans_with_the_installed_sdk() -> None:
    """The real sink over langfuse 5.x, exporting to memory (no network): tree, times, trace attrs."""
    pytest.importorskip("langfuse")
    from langfuse import Langfuse
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    from app.observability.langfuse_trace import TRACER_NAME, LangfuseTraceSink
    from app.observability.turn_trace import build_turn
    from tests.observability.trace_support import at, bag_for

    def ns(moment):  # type: ignore[no-untyped-def]
        return int(moment.timestamp() * 1_000_000) * 1000

    exporter = InMemorySpanExporter()
    scores: list[dict[str, object]] = []

    def factory() -> tuple[object, object]:
        provider = TracerProvider()
        client = Langfuse(
            public_key="pk-trace-test", secret_key="sk-trace-test", base_url="http://localhost:9",
            tracer_provider=provider, span_exporter=exporter,
        )
        client.create_score = lambda **kw: scores.append(kw)  # type: ignore[method-assign]
        return client, provider.get_tracer(TRACER_NAME, attributes={"public_key": "pk-trace-test"})

    sink = LangfuseTraceSink(factory)
    turn = build_turn(bag_for(), False)
    sink.record_turn(turn)
    sink.flush(5.0)
    spans = {s.name: s for s in exporter.get_finished_spans()}
    assert len(spans) == len(turn.observations) + 1
    root = spans["manager_turn"]
    assert root.parent is not None and root.parent.is_remote  # the forced trace id, no real parent
    assert {s.context.trace_id for s in spans.values()} == {int(turn.trace_id, 16)}
    assert root.start_time == ns(at(0))
    assert root.end_time == ns(at(590))
    analyzer, gen = spans["analyzer"], spans["llm.complete"]
    assert gen.parent.span_id == analyzer.context.span_id  # type: ignore[union-attr]
    assert analyzer.parent.span_id == spans["node.context_intelligence"].context.span_id  # type: ignore[union-attr]
    assert spans["session.load"].start_time == ns(at(0))
    for span in spans.values():  # trace-level attributes on every observation
        assert span.attributes["session.id"] == turn.session_id  # type: ignore[index]
        assert span.attributes["user.id"] == turn.user_id  # type: ignore[index]
        assert "app:debt-renegotiation-copilot" in span.attributes["langfuse.trace.tags"]  # type: ignore[index,operator]
    assert root.attributes["langfuse.observation.type"] == "span"  # type: ignore[index]
    assert spans["mcp.call get_customer_context"].attributes["langfuse.observation.type"] == "tool"  # type: ignore[index]
    assert gen.attributes["langfuse.observation.model.name"] == "m"  # type: ignore[index]
    assert [(s["name"], s["data_type"]) for s in scores] == [
        ("readiness_status", "CATEGORICAL"), ("tool_success", "BOOLEAN"),
        ("analysis_accepted", "BOOLEAN"),
    ]
    assert scores[1]["value"] == 1.0 and scores[0]["value"] == "READY"
    assert all(s["trace_id"] == turn.trace_id for s in scores)


# ------------------------------------------------------------------ failure isolation and flush


class BlockingSink(FakeTraceSink):
    """`flush` blocks until released, like a slow backend."""

    def __init__(self) -> None:
        super().__init__()
        self.started = threading.Event()
        self.release = threading.Event()
        self.starts = 0

    def flush(self, timeout_s: float) -> None:
        self.starts += 1
        self.started.set()
        self.release.wait(10)


async def untraced_response() -> object:
    store = InMemoryRunStore()
    graph = build_graph(FakeContextRunner(), FakeDecisionRunner(), store)
    return await WorkflowRunner(graph, store).run("mgr-001", "t-1", REQUEST)


async def test_failing_sink_never_changes_the_response(
    capsys: pytest.CaptureFixture[str],
) -> None:
    runner, store = traced_runner(FakeTraceSink(error=RuntimeError("secret detail")))
    response = await runner.run("mgr-001", "t-1", REQUEST)
    assert response == await untraced_response()
    assert [e.event for e in store.get_run("t-1") or []][-1] == "run.end"
    err = capsys.readouterr().err
    assert err.count("observer.export_error RuntimeError") == 1 and "secret detail" not in err


async def test_builder_error_is_swallowed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from app.observability import langfuse_trace

    def boom(*args: object, **kwargs: object) -> object:
        raise ValueError("odd event with secret detail")

    monkeypatch.setattr(langfuse_trace, "build_turn", boom)
    sink = FakeTraceSink()
    runner, _ = traced_runner(sink)
    assert await runner.run("mgr-001", "t-1", REQUEST) == await untraced_response()
    assert sink.turns == []  # nothing is sent for that turn
    err = capsys.readouterr().err
    assert "observer.export_error ValueError" in err and "secret detail" not in err


async def test_flush_runs_in_background_without_join() -> None:
    sink = BlockingSink()
    runner, _ = traced_runner(sink)
    try:
        response = await asyncio.wait_for(runner.run("mgr-001", "t-1", REQUEST), timeout=5)
        assert response is not None and len(sink.turns) == 1
        assert sink.started.wait(5)  # the flush began on its own thread...
        assert not sink.release.is_set()  # ...and the response did not wait for it
    finally:
        sink.release.set()


async def test_only_one_flush_thread_at_a_time() -> None:
    sink = BlockingSink()
    runner, _ = traced_runner(sink)
    try:
        for i in range(3):
            await runner.run("mgr-001", f"t-{i}", REQUEST)
        assert sink.started.wait(5)
        assert len(sink.turns) == 3 and sink.starts == 1
    finally:
        sink.release.set()
    for thread in threading.enumerate():
        if thread is not threading.current_thread() and thread.daemon:
            thread.join(2)
    await runner.run("mgr-001", "t-after", REQUEST)  # the previous flush ended: a new one starts
    for _ in range(100):
        if sink.starts == 2:
            break
        await asyncio.sleep(0.02)
    assert sink.starts == 2


def test_shutdown_flushes_the_trace_sink() -> None:
    from app.observability import shutdown_adapters

    sink = FakeTraceSink()
    observer = CompositeObserver(InMemoryRunStore(), LangfuseTraceObserver(sink, include_payloads=False))
    shutdown_adapters(observer, FakeLLMClient("x"))
    assert sink.flushes == [5.0]
