import sys
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from app.observability import EventContext, make_event, otel_trace_id, pseudonym
from app.observability.otel import OtelObserver

NOW = datetime(2026, 12, 7, 12, 0, 0, tzinfo=UTC)
EVENT_TYPES = [
    "run.start", "node.context", "session.load", "mcp.call", "rag.search", "llm.call",
    "guardrail.input", "guardrail.output", "context.validator", "readiness.result",
    "routing.decision", "simulation.result", "persist.decision", "run.end",
]


def rig() -> tuple[OtelObserver, InMemorySpanExporter]:
    exporter = InMemorySpanExporter()
    return OtelObserver(exporter, service_name="svc", batch=False), exporter


def ctx(trace: str = "tr-1") -> EventContext:
    return EventContext(
        trace_id=trace, session_id="s-1", context_version=3, manager_id="mgr-001",
        customer_id="cus-001",
    )


def test_every_event_type_becomes_a_span() -> None:
    obs, exporter = rig()
    for i, name in enumerate(EVENT_TYPES):
        obs.emit(make_event(ctx(), name, "step", duration_ms=10, now=NOW + timedelta(seconds=i)))
    spans = exporter.get_finished_spans()
    assert len(spans) == len(EVENT_TYPES) - 1  # run.start and run.end share the root span
    names = {s.name for s in spans}
    assert {n for n in EVENT_TYPES if n not in ("run.start", "run.end")} <= names
    assert "run" in names
    assert len({s.context.trace_id for s in spans}) == 1


def test_trace_id_mapping_uuid_and_free_text() -> None:
    obs, exporter = rig()
    u = str(uuid.uuid4())
    obs.emit(make_event(ctx(u), "mcp.call", "mcp", now=NOW))
    obs.emit(make_event(ctx("free text"), "mcp.call", "mcp", now=NOW))
    a, b = exporter.get_finished_spans()
    assert a.context.trace_id == uuid.UUID(u).int == otel_trace_id(u)
    assert b.context.trace_id == otel_trace_id("free text")
    assert a.attributes["app.trace_id"] == u and b.attributes["app.trace_id"] == "free text"


def test_span_duration_and_attributes() -> None:
    obs, exporter = rig()
    obs.emit(make_event(ctx(), "mcp.call", "mcp", duration_ms=250, now=NOW, tool="get_x", n=2))
    (span,) = exporter.get_finished_spans()
    assert span.end_time - span.start_time == 250_000_000
    a = span.attributes
    assert a["app.event"] == "mcp.call" and a["app.step"] == "mcp" and a["app.status"] == "ok"
    assert a["app.session_id"] == "s-1" and a["app.context_version"] == 3
    assert a["app.data.tool"] == "get_x" and a["app.data.n"] == 2
    assert a["app.manager_id"] == pseudonym("mgr-001")
    assert span.resource.attributes["service.name"] == "svc"


def test_error_event_sets_span_error_status() -> None:
    obs, exporter = rig()
    obs.emit(make_event(ctx(), "mcp.call", "mcp", "error", error_code="MCP_TIMEOUT", now=NOW))
    (span,) = exporter.get_finished_spans()
    assert span.status.status_code is StatusCode.ERROR
    assert span.attributes["app.error_code"] == "MCP_TIMEOUT"
    assert span.attributes["app.status"] == "error"


def test_run_events_form_the_root() -> None:
    obs, exporter = rig()
    obs.emit(make_event(ctx(), "run.start", "run", now=NOW))
    obs.emit(make_event(ctx(), "mcp.call", "mcp", duration_ms=5, now=NOW + timedelta(seconds=1)))
    assert exporter.get_finished_spans()[0].name == "mcp.call"  # root is still open
    obs.emit(make_event(ctx(), "run.end", "run", duration_ms=2000, now=NOW + timedelta(seconds=2)))
    child, root = exporter.get_finished_spans()
    assert root.name == "run" and root.parent is None
    assert child.parent is not None and child.parent.span_id == root.context.span_id
    assert root.end_time - root.start_time == 2_000_000_000
    assert root.attributes["app.duration_ms"] == 2000


def test_failing_exporter_never_raises(capsys: pytest.CaptureFixture[str]) -> None:
    class Boom(SpanExporter):
        def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
            raise RuntimeError("secret detail must not be printed")

    obs = OtelObserver(Boom(), service_name="svc", batch=False)
    obs.emit(make_event(ctx(), "mcp.call", "mcp", now=NOW))
    obs.emit(make_event(ctx(), "run.end", "run", now=NOW))
    obs.flush(0.1)
    obs.shutdown()
    err = capsys.readouterr().err
    assert "observer.export_error RuntimeError" in err
    assert "secret detail" not in err
    assert sys.stderr is not None
