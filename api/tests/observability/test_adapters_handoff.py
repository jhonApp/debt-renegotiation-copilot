"""AC-9: a real ContextWorker run reaches the adapters the way RF-09 will wire them."""

from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.config import load_settings
from app.llm import FakeLLMClient
from app.observability import (
    EventContext,
    InMemoryRunStore,
    build_observer,
    reset_trace_context,
    set_trace_context,
    wrap_llm,
)
from app.observability import otel as otel_module
from app.observability.observer import CompositeObserver
from tests.context.fakes import DB, LoggingLLM, Rig
from tests.context.states import fixture_text
from tests.observability.test_langfuse_llm import FakeSink

VALID = fixture_text("scenario1_valid.json")


def adapters(monkeypatch, exporter: InMemorySpanExporter, store: InMemoryRunStore):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(
        otel_module.OtelObserver, "from_settings",
        classmethod(lambda cls, s: cls(exporter, service_name=s.otel_service_name, batch=False)),
    )
    settings = load_settings({
        "DATABASE_URL": DB, "OTEL_ENABLED": "true", "OTEL_EXPORTER_OTLP_ENDPOINT": "http://c:4318",
        "LANGFUSE_ENABLED": "true", "LANGFUSE_PUBLIC_KEY": "pk-t", "LANGFUSE_SECRET_KEY": "sk-t",
    })
    observer = build_observer(settings, store)
    assert isinstance(observer, CompositeObserver)
    return settings, observer


async def test_context_worker_run_reaches_otel_with_one_trace_id(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    exporter, store = InMemorySpanExporter(), InMemoryRunStore()
    _, observer = adapters(monkeypatch, exporter, store)
    rig = Rig(LoggingLLM(VALID, log=[]), observer=observer)
    await rig.run()
    spans = exporter.get_finished_spans()
    names = [s.name for s in spans]
    assert "llm.call" in names and "guardrail.output" in names
    assert len({s.context.trace_id for s in spans}) == 1
    assert {s.attributes["app.trace_id"] for s in spans} == {"tr-1"}
    assert [e.event for e in store.all_events()] == names  # same events as the store saw


async def test_analyzer_calls_the_wrapped_client(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.observability import langfuse_llm

    sink = FakeSink()
    monkeypatch.setattr(
        langfuse_llm.LangfuseSink, "from_settings", classmethod(lambda cls, s: sink)  # type: ignore[arg-type]
    )
    settings, _ = adapters(monkeypatch, InMemorySpanExporter(), InMemoryRunStore())
    inner = FakeLLMClient(VALID)
    wrapped = wrap_llm(settings, inner)
    assert isinstance(wrapped, langfuse_llm.LangfuseLLMClient)
    rig = Rig(wrapped)
    token = set_trace_context(EventContext(trace_id="tr-1", session_id="s-1"))
    try:
        await rig.run()
    finally:
        reset_trace_context(token)
    assert len(inner.requests) == 1
    (gen,) = sink.records
    assert gen.trace_id == "tr-1" and gen.status == "ok" and gen.input_text is None
