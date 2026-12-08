"""Observer protocol and its implementations (ADR-011): JSON Lines on a stream and a composite."""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Protocol, TextIO

from app.observability.events import Event, EventContext, make_event


class Observer(Protocol):
    def emit(self, event: Event) -> None: ...


class JsonLinesObserver:
    """One JSON object per line. Never raises: observability must not break a run."""

    def __init__(self, stream: TextIO | None = None) -> None:
        self._stream = stream if stream is not None else sys.stdout

    def emit(self, event: Event) -> None:
        try:
            self._stream.write(json.dumps(event.to_dict(), separators=(",", ":")) + "\n")
            self._stream.flush()
        except Exception:  # noqa: BLE001 - a logging failure is never a run failure
            return


class CompositeObserver:
    def __init__(self, *observers: Observer) -> None:
        self._observers = observers

    @property
    def members(self) -> tuple[Observer, ...]:
        return self._observers

    def emit(self, event: Event) -> None:
        for observer in self._observers:
            try:
                observer.emit(event)
            except Exception:  # noqa: BLE001 - one broken sink must not hide the others
                continue


class NullObserver:
    def emit(self, event: Event) -> None:
        return


@contextmanager
def timed_step(
    observer: Observer, ctx: EventContext, event: str, step: str, **data: Any
) -> Iterator[dict[str, Any]]:
    """Emit one event with the duration of the block. An exception is recorded and re-raised.

    The yielded dict collects extra data to attach (for example `found=True`).
    """
    extra: dict[str, Any] = dict(data)
    start = time.perf_counter()
    try:
        yield extra
    except Exception as exc:
        code = getattr(getattr(exc, "code", None), "value", None) or "INTERNAL"
        elapsed = int((time.perf_counter() - start) * 1000)
        observer.emit(
            make_event(
                ctx, event, step, "error", duration_ms=elapsed, error_code=str(code), **extra
            )
        )
        raise
    observer.emit(
        make_event(
            ctx, event, step, "ok", duration_ms=int((time.perf_counter() - start) * 1000), **extra
        )
    )
