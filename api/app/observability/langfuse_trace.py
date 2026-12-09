"""Langfuse step-level tracing (ADR-019): one trace per manager turn, built from the run's events.

`LangfuseTraceObserver` collects the events of the current turn into its `TurnBag` and, at
`run.end`, builds the tree (`turn_trace.build_turn`) and hands it to a `TraceSink`. Everything
that knows an SDK call name is in `LangfuseTraceSink`; the rest is plain Python. A failure of any
step is swallowed with one stderr line (the class name only): tracing never changes a response.

`LangfuseTraceSink` imports the optional `langfuse` package: build it only through
`build_observer`.
"""

from __future__ import annotations

import secrets
import threading
from collections.abc import Callable
from datetime import datetime
from typing import Any, Protocol

from app.config import Settings
from app.observability.events import Event
from app.observability.langfuse_llm import (
    FLUSH_TIMEOUT_S,
    GenerationRecord,
    GenerationSink,
    _report_error,
)
from app.observability.turn_bag import current_turn_bag
from app.observability.turn_trace import ObservationRecord, TurnRecord, build_turn

TRACER_NAME = "langfuse-sdk"  # the scope name the SDK exports (a public constant of its filter)


class TraceSink(Protocol):
    def record_turn(self, turn: TurnRecord) -> None: ...

    def flush(self, timeout_s: float) -> None: ...


class TurnRecorderSink:
    """A `GenerationSink` that puts the model generation in the turn's bag (no SDK call).

    Outside a turn there is no bag: the generation then goes to the loose-generation sink of
    ADR-015, built on first use, so the model call is still recorded.
    """

    def __init__(self, fallback: Callable[[], GenerationSink] | None = None) -> None:
        self._fallback_factory = fallback
        self._fallback: GenerationSink | None = None

    def record(self, generation: GenerationRecord) -> None:
        bag = current_turn_bag()
        if bag is not None:
            bag.add_generation(generation)
            return
        if self._fallback_factory is None:
            return
        if self._fallback is None:
            self._fallback = self._fallback_factory()
        self._fallback.record(generation)

    def flush(self, timeout_s: float) -> None:
        if self._fallback is not None:
            self._fallback.flush(timeout_s)


class LangfuseTraceObserver:
    """Joins the `CompositeObserver` when LANGFUSE_ENABLED is true."""

    def __init__(self, sink: TraceSink, *, include_payloads: bool) -> None:
        self._sink = sink
        self._include_payloads = include_payloads
        self._lock = threading.Lock()
        self._flusher: threading.Thread | None = None

    def emit(self, event: Event) -> None:
        bag = current_turn_bag()
        if bag is None:
            return
        try:
            bag.events.append(event)
            if event.event != "run.end":
                return
            self._sink.record_turn(build_turn(bag, self._include_payloads))
            self._flush_in_background()
        except Exception as exc:  # noqa: BLE001 - tracing never changes a response
            _report_error(exc)

    def shutdown(self) -> None:
        self._sink.flush(FLUSH_TIMEOUT_S)

    def _flush_in_background(self) -> None:
        """At most one daemon flush at a time; never joined on the response path."""
        with self._lock:
            if self._flusher is not None and self._flusher.is_alive():
                return
            self._flusher = threading.Thread(target=self._flush_quietly, daemon=True)
            self._flusher.start()

    def _flush_quietly(self) -> None:
        try:
            self._sink.flush(FLUSH_TIMEOUT_S)
        except Exception as exc:  # noqa: BLE001
            _report_error(exc)


def _ns(moment: datetime) -> int:
    return int(moment.timestamp() * 1_000_000) * 1000


class LangfuseTraceSink:
    """The real sink, over the Langfuse SDK (the only place that knows its call names).

    The SDK has no explicit start time on `start_observation` (ADR-019), so the spans are made
    retroactively on an OpenTelemetry provider that the client also exports from (its public
    `tracer_provider` argument) and wrapped in the SDK's public observation classes. The client
    is built on the first turn, so building the observer has no side effect.
    """

    def __init__(self, factory: Callable[[], tuple[Any, Any]]) -> None:
        self._factory = factory
        self._lock = threading.Lock()
        self._client: Any = None
        self._tracer: Any = None

    @classmethod
    def from_settings(cls, settings: Settings) -> LangfuseTraceSink:
        def factory() -> tuple[Any, Any]:
            from langfuse import Langfuse
            from opentelemetry.sdk.trace import TracerProvider

            provider = TracerProvider()
            client = Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
                base_url=settings.langfuse_host,
                timeout=int(FLUSH_TIMEOUT_S),
                tracer_provider=provider,
            )
            # The SDK exports only spans of its own scope that carry this project's public key.
            tracer = provider.get_tracer(
                TRACER_NAME, attributes={"public_key": settings.langfuse_public_key}
            )
            return client, tracer

        return cls(factory)

    def _ready(self) -> tuple[Any, Any]:
        with self._lock:
            if self._client is None:
                self._client, self._tracer = self._factory()
            return self._client, self._tracer

    def record_turn(self, turn: TurnRecord) -> None:
        from langfuse import propagate_attributes
        from opentelemetry import context as otel_context
        from opentelemetry import trace as otel_trace

        client, tracer = self._ready()
        attributes = {k: str(v) for k, v in turn.metadata.items() if v is not None}
        with propagate_attributes(
            session_id=turn.session_id, user_id=turn.user_id, tags=list(turn.tags),
            trace_name=turn.name, metadata=attributes,
        ):
            base = otel_context.get_current()
            remote = otel_trace.NonRecordingSpan(otel_trace.SpanContext(
                trace_id=int(turn.trace_id, 16), span_id=secrets.randbits(63) | 1,
                is_remote=True, trace_flags=otel_trace.TraceFlags(otel_trace.TraceFlags.SAMPLED),
            ))
            root_ctx = otel_trace.set_span_in_context(remote, base)
            root = self._span(
                client, tracer, root_ctx, turn.name, "span", turn.start, True,
                input=turn.input, output=turn.output, metadata=turn.metadata, level=turn.level,
                status_message=turn.status_message,
            )
            spans: dict[str, tuple[Any, Any]] = {"root": root}
            for obs in turn.observations:
                parent_ctx = otel_trace.set_span_in_context(spans[obs.parent_id][1], base)
                spans[obs.id] = self._observation(client, tracer, parent_ctx, obs)
            for obs in turn.observations:
                spans[obs.id][0].end(end_time=_ns(obs.end))
            root[0].end(end_time=_ns(turn.end))
        for score in turn.scores:
            client.create_score(
                name=score.name, trace_id=turn.trace_id, data_type=score.data_type,
                value=(1.0 if score.value else 0.0) if isinstance(score.value, bool)
                else score.value,
            )

    def _observation(
        self, client: Any, tracer: Any, ctx: Any, obs: ObservationRecord
    ) -> tuple[Any, Any]:
        extra: dict[str, Any] = {}
        if obs.type == "generation":
            extra = {
                "model": obs.model, "usage_details": obs.usage,
                "cost_details": {"total": obs.cost_usd} if obs.cost_usd is not None else None,
            }
        return self._span(
            client, tracer, ctx, obs.name, obs.type, obs.start, False, input=obs.input,
            output=obs.output, metadata=obs.metadata, level=obs.level,
            status_message=obs.status_message, **extra,
        )

    @staticmethod
    def _span(
        client: Any, tracer: Any, ctx: Any, name: str, kind: str, start: datetime, as_root: bool,
        **fields: Any,
    ) -> tuple[Any, Any]:
        import langfuse

        classes = {
            "span": langfuse.LangfuseSpan, "tool": langfuse.LangfuseTool,
            "retriever": langfuse.LangfuseRetriever, "event": langfuse.LangfuseEvent,
            "generation": langfuse.LangfuseGeneration,
        }
        otel_span = tracer.start_span(
            name, context=ctx, start_time=_ns(start),
            attributes={langfuse.LangfuseOtelSpanAttributes.AS_ROOT: True} if as_root else None,
        )
        wrapper = classes[kind](otel_span=otel_span, langfuse_client=client, **fields)
        return wrapper, otel_span

    def flush(self, timeout_s: float) -> None:
        """Flush in a helper thread so that a slow backend never blocks longer than the bound."""
        if self._client is None:
            return
        worker = threading.Thread(target=self._client.flush, daemon=True)
        worker.start()
        worker.join(timeout_s)
