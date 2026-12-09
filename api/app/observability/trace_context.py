"""Correlation helpers for the optional adapters (ADR-015).

The trace context lets the Langfuse decorator tag a generation with the run it belongs to
without changing the `LLMClient` port. Ids that leave the process are pseudonymized.
"""

from __future__ import annotations

import hashlib
from contextvars import ContextVar, Token
from uuid import UUID

from app.observability.events import EventContext

_TRACE_CONTEXT: ContextVar[EventContext | None] = ContextVar("trace_context", default=None)


def set_trace_context(ctx: EventContext) -> Token[EventContext | None]:
    """Bind the run's context to the current task. Call once per run, before the first LLM call."""
    return _TRACE_CONTEXT.set(ctx)


def reset_trace_context(token: Token[EventContext | None]) -> None:
    _TRACE_CONTEXT.reset(token)


def current_trace_context() -> EventContext | None:
    return _TRACE_CONTEXT.get()


def pseudonym(value: str | None) -> str | None:
    """First 16 hex characters of the sha256 of an id; None stays None."""
    if value is None:
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def otel_trace_id(trace_id: str) -> int:
    """Map the app's trace id to a non-zero 128-bit OpenTelemetry trace id.

    A UUID maps to its own 128 bits; any other text maps to a truncated sha256.
    """
    try:
        value = UUID(trace_id).int
    except ValueError:
        value = int(hashlib.sha256(trace_id.encode("utf-8")).hexdigest()[:32], 16)
    return value or 1
