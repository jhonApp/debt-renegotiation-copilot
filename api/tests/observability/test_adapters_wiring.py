"""RF-10 wiring: composition root, run context, shutdown hook and the end-to-end hand-off (AC-9)."""

from __future__ import annotations

import dataclasses
import threading
import time
from typing import Any

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app import composition
from app.config import load_settings
from app.context import ContextWorker
from app.errors import AppError, ErrorCode
from app.http.app import create_app
from app.llm import FakeLLMClient
from app.observability import (
    NullObserver,
    otel_trace_id,
    shutdown_adapters,
)
from app.observability import otel as otel_module
from app.observability.langfuse_llm import LangfuseLLMClient, LangfuseSink
from app.observability.langfuse_trace import LangfuseTraceSink
from app.observability.trace_context import current_trace_context
from app.workflow import WorkflowRunner, build_graph
from tests.context.fakes import FakeMcp, FakeRag, InMemoryRepository, message_request
from tests.context.states import NOW, customer_context, fixture_text, make_record, search_result
from tests.http.fakes import DB_URL, FakeContextRunner, FakeDecisionRunner, make_deps
from tests.observability.test_langfuse_llm import FakeSink
from tests.observability.trace_support import FakeTraceSink

VALID = fixture_text("scenario1_valid.json")
ENV_BOTH = {
    "DATABASE_URL": DB_URL, "OTEL_ENABLED": "true",
    "OTEL_EXPORTER_OTLP_ENDPOINT": "http://collector:4318", "LANGFUSE_ENABLED": "true",
    "LANGFUSE_PUBLIC_KEY": "pk-t", "LANGFUSE_SECRET_KEY": "sk-t",
    "OPENROUTER_API_KEY": "or-test", "LLM_MODEL": "vendor/model",
}


def real_worker(sessions: Any, mcp: Any, rag: Any, llm: Any, settings: Any, observer: Any) -> Any:
    """A real ContextWorker over fakes, keeping the llm and observer that build_deps passed."""
    log: list[str] = []
    return ContextWorker(
        InMemoryRepository(make_record(), log=log), FakeMcp(customer_context(), log),
        FakeRag(search_result(), log), llm, settings, observer, clock=lambda: NOW,
    )


async def test_trace_context_reaches_the_analyzer_inside_the_graph() -> None:
    sink = FakeSink()
    inner = FakeLLMClient(VALID)
    llm = LangfuseLLMClient(inner, sink, include_text=False)
    worker = real_worker(None, None, None, llm, load_settings({"DATABASE_URL": DB_URL}), NullObserver())
    runner = WorkflowRunner(build_graph(worker, FakeDecisionRunner(), NullObserver()), NullObserver())
    assert current_trace_context() is None
    await runner.run("mgr-001", "tr-ctx", message_request())
    (gen,) = sink.records
    assert gen.trace_id == "tr-ctx" and gen.session_id == str(message_request().session_id)
    assert current_trace_context() is None  # reset after the run


async def test_trace_context_is_reset_when_the_run_fails() -> None:
    error = AppError(ErrorCode.INTERNAL, "boom")
    runner = WorkflowRunner(
        build_graph(FakeContextRunner(error=error), FakeDecisionRunner(), NullObserver()),
        NullObserver(),
    )
    with pytest.raises(AppError):
        await runner.run("mgr-001", "tr-x", message_request())
    assert current_trace_context() is None


async def test_build_deps_with_both_flags_reaches_both_backends(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    exporter, sink = InMemorySpanExporter(), FakeSink()
    monkeypatch.setattr(
        otel_module.OtelObserver, "from_settings",
        classmethod(lambda cls, s: cls(exporter, service_name=s.otel_service_name, batch=False)),
    )
    monkeypatch.setattr(LangfuseSink, "from_settings", classmethod(lambda cls, s: sink))
    trace_sink = FakeTraceSink()  # RF-16: the turn's trace goes to its own sink
    monkeypatch.setattr(
        LangfuseTraceSink, "from_settings", classmethod(lambda cls, s: trace_sink)
    )
    monkeypatch.setattr(
        composition.OpenRouterClient, "from_settings", classmethod(lambda cls, s: FakeLLMClient(VALID))
    )
    monkeypatch.setattr(composition, "ContextWorker", real_worker)
    monkeypatch.setattr(composition, "DecisionWorker", lambda *a, **k: FakeDecisionRunner())

    deps = composition.build_deps(load_settings(ENV_BOTH))
    await deps.runner.run("mgr-001", "tr-e2e", message_request())

    spans = exporter.get_finished_spans()
    assert len({s.context.trace_id for s in spans}) == 1
    assert spans[0].context.trace_id == otel_trace_id("tr-e2e")
    root = [s for s in spans if s.name == "run"]
    assert len(root) == 1 and root[0].parent is None
    assert {"llm.call", "node.decision"} <= {s.name for s in spans}
    # RF-16 (ADR-019): inside a turn the generation is nested in the trace tree, not loose.
    assert sink.records == []
    (turn,) = trace_sink.turns
    (gen,) = [o for o in turn.observations if o.type == "generation"]
    assert turn.metadata["app_trace_id"] == "tr-e2e" and gen.input["model"] is not None
    # Payloads are off: the generation input holds exactly provider and model, never any text.
    assert gen.level is None and set(gen.input) == {"provider", "model"}
    assert len(deps.shutdown) == 1


def test_flags_off_composition_is_unchanged() -> None:
    deps = composition.build_deps(load_settings({"DATABASE_URL": DB_URL}))
    assert not isinstance(deps.observer, type(None))
    assert type(deps.observer).__name__ == "CompositeObserver"
    assert len(deps.observer.members) == 2  # type: ignore[attr-defined]


class Closeable:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def emit(self, event: Any) -> None:
        return

    def shutdown(self) -> None:
        self.calls.append("shutdown")

    def flush(self, timeout_s: float = 5.0) -> None:
        self.calls.append("flush")


def test_shutdown_adapters_flushes_and_closes() -> None:
    obs, llm = Closeable(), Closeable()
    shutdown_adapters(composition.CompositeObserver(NullObserver(), obs), llm)  # type: ignore[arg-type]
    assert obs.calls == ["shutdown"] and llm.calls == ["flush"]


def test_shutdown_adapters_is_bounded_and_never_raises() -> None:
    release = threading.Event()

    class Slow(Closeable):
        def shutdown(self) -> None:
            release.wait(2)

    class Broken(Closeable):
        def flush(self, timeout_s: float = 5.0) -> None:
            raise RuntimeError("down")

    start = time.perf_counter()
    shutdown_adapters(Slow(), Broken(), timeout_s=0.1)  # type: ignore[arg-type]
    release.set()
    assert time.perf_counter() - start < 1.5


async def test_lifespan_runs_the_shutdown_hooks(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    rig = make_deps()
    deps = dataclasses.replace(rig.deps, shutdown=(lambda: calls.append("hook"),))
    app = create_app(deps)
    async with app.router.lifespan_context(app):
        assert calls == []
    assert calls == ["hook"]


async def test_a_slow_shutdown_hook_does_not_block_the_app(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.http import app as app_module

    monkeypatch.setattr(app_module, "SHUTDOWN_TIMEOUT_S", 0.05)
    release = threading.Event()
    deps = dataclasses.replace(
        make_deps().deps, shutdown=(lambda: release.wait(2), lambda: (_ for _ in ()).throw(RuntimeError("x")))  # type: ignore[arg-type,return-value]
    )
    app = create_app(deps)
    start = time.perf_counter()
    async with app.router.lifespan_context(app):
        pass
    release.set()
    assert time.perf_counter() - start < 1.5
