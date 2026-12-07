"""Event model: common fields of docs/observability.md plus a content-key guard.

The guard drops the same keys as the Go logger (mcp-server/internal/obs/obs.go) so that a bug
never writes message text, prompts, raw model output or document text into a log.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

FORBIDDEN_KEYS = frozenset(
    {"message", "prompt", "raw_output", "document_text", "content", "payload", "name"}
)
STATUSES = frozenset({"ok", "error", "retry", "skipped"})


def sanitize(data: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Return a copy of `data` without forbidden keys (recursively) and how many were dropped."""
    dropped = 0
    clean: dict[str, Any] = {}
    for key, value in data.items():
        if key in FORBIDDEN_KEYS:
            dropped += 1
            continue
        if isinstance(value, dict):
            value, inner = sanitize(value)
            dropped += inner
        clean[key] = value
    return clean, dropped


@dataclass(frozen=True)
class EventContext:
    """Correlation ids shared by every event of one run."""

    trace_id: str
    session_id: str | None = None
    context_version: int | None = None
    manager_id: str | None = None
    customer_id: str | None = None


@dataclass(frozen=True)
class Event:
    ts: str
    trace_id: str
    event: str
    step: str
    status: str
    session_id: str | None = None
    context_version: int | None = None
    manager_id: str | None = None
    customer_id: str | None = None
    component: str = "python"
    duration_ms: int | None = None
    error_code: str | None = None
    data: dict[str, Any] = field(default_factory=dict)
    dropped_keys: int = 0

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "ts": self.ts,
            "trace_id": self.trace_id,
            "session_id": self.session_id,
            "context_version": self.context_version,
            "manager_id": self.manager_id,
            "customer_id": self.customer_id,
            "component": self.component,
            "event": self.event,
            "step": self.step,
            "status": self.status,
            "duration_ms": self.duration_ms,
            "error_code": self.error_code,
        }
        if self.data:
            out["data"] = self.data
        if self.dropped_keys:
            out["dropped_keys"] = self.dropped_keys
        return out


def make_event(
    ctx: EventContext,
    event: str,
    step: str,
    status: str = "ok",
    *,
    duration_ms: int | None = None,
    error_code: str | None = None,
    now: datetime | None = None,
    **data: Any,
) -> Event:
    """Build an event from a context; extra keyword arguments go to `data` through the guard."""
    if status not in STATUSES:
        raise ValueError(f"unknown status {status!r}")
    clean, dropped = sanitize(data)
    stamp = (now or datetime.now(UTC)).astimezone(UTC).isoformat().replace("+00:00", "Z")
    return Event(
        ts=stamp,
        trace_id=ctx.trace_id,
        session_id=ctx.session_id,
        context_version=ctx.context_version,
        manager_id=ctx.manager_id,
        customer_id=ctx.customer_id,
        event=event,
        step=step,
        status=status,
        duration_ms=duration_ms,
        error_code=error_code,
        data=clean,
        dropped_keys=dropped,
    )
