from datetime import UTC, datetime

from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.observability import EventContext, make_event, pseudonym
from app.observability.events import FORBIDDEN_KEYS
from app.observability.otel import OtelObserver

NOW = datetime(2026, 12, 7, 12, 0, 0, tzinfo=UTC)


def test_no_forbidden_key_reaches_a_span() -> None:
    exporter = InMemorySpanExporter()
    obs = OtelObserver(exporter, service_name="svc", batch=False)
    ctx = EventContext(trace_id="tr-1", manager_id="mgr-001", customer_id="cus-001")
    event = make_event(
        ctx, "llm.call", "analyze", now=NOW, prompt="SECRET PROMPT", message="SECRET MSG",
        nested={"content": "SECRET", "ok": 1}, tool="t",
    )
    obs.emit(event)
    # a hand-built event that skipped the guard is re-sanitized by the adapter
    from dataclasses import replace

    obs.emit(replace(event, data={"raw_output": "SECRET RAW", "payload": {"name": "SECRET N"}}))
    for span in exporter.get_finished_spans():
        for key, value in span.attributes.items():
            assert not any(f".{bad}" in key for bad in FORBIDDEN_KEYS), key
            assert "SECRET" not in str(value)


def test_ids_are_pseudonymized() -> None:
    exporter = InMemorySpanExporter()
    obs = OtelObserver(exporter, service_name="svc", batch=False)
    ctx = EventContext(trace_id="tr-1", manager_id="mgr-001", customer_id="cus-001")
    obs.emit(make_event(ctx, "mcp.call", "mcp", now=NOW))
    (span,) = exporter.get_finished_spans()
    assert span.attributes["app.manager_id"] == pseudonym("mgr-001")
    assert span.attributes["app.customer_id"] == pseudonym("cus-001")
    assert "mgr-001" not in str(dict(span.attributes)) and "cus-001" not in str(dict(span.attributes))
