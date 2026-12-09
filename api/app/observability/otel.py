"""OpenTelemetry observer (ADR-015): every `Event` becomes one span, exported over OTLP/HTTP.

Spans are created retroactively (start = `ts` - `duration_ms`, end = `ts`), so the workers stay
untouched. Events of a run share one trace id; `run.start` opens the run's root span and
`run.end` closes it. Only data already sanitized by `make_event` leaves the process, re-checked
against `FORBIDDEN_KEYS`, and manager and customer ids are pseudonymized.

This module imports the optional `opentelemetry` packages: load it only through `build_observer`.
"""

from __future__ import annotations

import json
import sys
import threading
from collections import OrderedDict
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.sdk.trace.id_generator import RandomIdGenerator
from opentelemetry.trace import Span, SpanKind, Status, StatusCode

from app.config import Settings
from app.observability.events import Event, sanitize
from app.observability.trace_context import otel_trace_id, pseudonym

FLUSH_TIMEOUT_S = 5.0
MAX_OPEN_ROOTS = 500
_TRACES_PATH = "/v1/traces"


def _report_export_error(exc: BaseException) -> None:
    """One stderr line per failure, with the exception class only (never content)."""
    try:
        print(f"observer.export_error {type(exc).__name__}", file=sys.stderr)
    except Exception:  # noqa: BLE001 - reporting must not raise either
        return


class GuardedExporter(SpanExporter):
    """Wraps an exporter so that a backend failure is reported once and never raised."""

    def __init__(self, inner: SpanExporter) -> None:
        self._inner = inner

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        try:
            result = self._inner.export(spans)
        except Exception as exc:  # noqa: BLE001 - a dead collector never breaks a run
            _report_export_error(exc)
            return SpanExportResult.FAILURE
        if result is not SpanExportResult.SUCCESS:
            _report_export_error(RuntimeError("export failed"))
        return result

    def shutdown(self) -> None:
        try:
            self._inner.shutdown()
        except Exception as exc:  # noqa: BLE001
            _report_export_error(exc)

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        try:
            return self._inner.force_flush(timeout_millis)
        except Exception as exc:  # noqa: BLE001
            _report_export_error(exc)
            return False


class _TraceIdGenerator(RandomIdGenerator):
    """Uses the trace id set for the current thread, else a random one."""

    def __init__(self) -> None:
        self._local = threading.local()

    def use(self, trace_id: int | None) -> None:
        self._local.trace_id = trace_id

    def generate_trace_id(self) -> int:
        forced: int | None = getattr(self._local, "trace_id", None)
        return forced if forced is not None else super().generate_trace_id()


def build_exporter(settings: Settings) -> SpanExporter:
    """OTLP/HTTP exporter for `OTEL_EXPORTER_OTLP_ENDPOINT` (the base URL or the full path)."""
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

    endpoint = (settings.otel_exporter_otlp_endpoint or "").rstrip("/")
    if not endpoint.endswith(_TRACES_PATH):
        endpoint += _TRACES_PATH
    return OTLPSpanExporter(endpoint=endpoint, timeout=int(FLUSH_TIMEOUT_S))


def _flatten(prefix: str, value: Any, out: dict[str, Any]) -> None:
    if isinstance(value, dict):
        for key, inner in value.items():
            _flatten(f"{prefix}.{key}", inner, out)
    elif isinstance(value, bool | int | float | str):
        out[prefix] = value
    elif value is not None:
        out[prefix] = json.dumps(value, default=str, separators=(",", ":"))


def _nanos(ts: str) -> int:
    return int(datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() * 1_000_000_000)


class OtelObserver:
    """Implements the `Observer` port. Never raises."""

    def __init__(
        self,
        exporter: SpanExporter,
        *,
        service_name: str,
        batch: bool = True,
    ) -> None:
        self._ids = _TraceIdGenerator()
        self._provider = TracerProvider(
            resource=Resource.create({"service.name": service_name}), id_generator=self._ids
        )
        guarded = GuardedExporter(exporter)
        self._provider.add_span_processor(
            BatchSpanProcessor(guarded, export_timeout_millis=int(FLUSH_TIMEOUT_S * 1000))
            if batch
            else SimpleSpanProcessor(guarded)
        )
        self._tracer = self._provider.get_tracer("app.observability")
        self._lock = threading.Lock()
        self._roots: OrderedDict[str, Span] = OrderedDict()

    @classmethod
    def from_settings(cls, settings: Settings) -> OtelObserver:
        return cls(build_exporter(settings), service_name=settings.otel_service_name)

    def emit(self, event: Event) -> None:
        try:
            with self._lock:
                self._emit(event)
        except Exception as exc:  # noqa: BLE001 - observability never breaks a run
            _report_export_error(exc)

    def flush(self, timeout_s: float = FLUSH_TIMEOUT_S) -> None:
        try:
            self._provider.force_flush(int(timeout_s * 1000))
        except Exception as exc:  # noqa: BLE001
            _report_export_error(exc)

    def shutdown(self) -> None:
        try:
            with self._lock:
                for root in self._roots.values():
                    root.end()
                self._roots.clear()
            self._provider.shutdown()
        except Exception as exc:  # noqa: BLE001
            _report_export_error(exc)

    # -- internals ---------------------------------------------------------------------------

    def _attributes(self, event: Event) -> dict[str, Any]:
        attrs: dict[str, Any] = {
            "app.trace_id": event.trace_id,
            "app.event": event.event,
            "app.step": event.step,
            "app.status": event.status,
            "app.component": event.component,
        }
        optional: dict[str, Any] = {
            "app.error_code": event.error_code,
            "app.session_id": event.session_id,
            "app.context_version": event.context_version,
            "app.manager_id": pseudonym(event.manager_id),
            "app.customer_id": pseudonym(event.customer_id),
            "app.duration_ms": event.duration_ms,
            "app.dropped_keys": event.dropped_keys or None,
        }
        attrs.update({k: v for k, v in optional.items() if v is not None})
        clean, _ = sanitize(event.data)
        _flatten("app.data", clean, attrs)
        return attrs

    def _start(self, name: str, event: Event, start_ns: int, parent: Span | None) -> Span:
        self._ids.use(otel_trace_id(event.trace_id) if parent is None else None)
        try:
            ctx = trace.set_span_in_context(parent) if parent is not None else None
            return self._tracer.start_span(
                name, context=ctx, kind=SpanKind.INTERNAL, start_time=start_ns,
                attributes=self._attributes(event),
            )
        finally:
            self._ids.use(None)

    @staticmethod
    def _finish(span: Span, event: Event, end_ns: int) -> None:
        if event.status == "error":
            span.set_status(Status(StatusCode.ERROR, event.error_code))
        span.end(end_time=end_ns)

    def _emit(self, event: Event) -> None:
        end_ns = _nanos(event.ts)
        start_ns = end_ns - (event.duration_ms or 0) * 1_000_000
        root = self._roots.get(event.trace_id)
        if event.event == "run.start":
            if root is None:
                self._roots[event.trace_id] = self._start("run", event, end_ns, None)
                while len(self._roots) > MAX_OPEN_ROOTS:
                    _, oldest = self._roots.popitem(last=False)
                    oldest.end()
            return
        if event.event == "run.end":
            if root is not None:
                self._roots.pop(event.trace_id, None)
                for key, value in self._attributes(event).items():
                    root.set_attribute(key, value)
                self._finish(root, event, end_ns)
            else:
                self._finish(self._start("run", event, start_ns, None), event, end_ns)
            return
        span = self._start(event.event, event, start_ns, root)
        self._finish(span, event, end_ns)
