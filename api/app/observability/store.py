"""In-memory store of the last runs, queryable by trace_id and session_id (ADR-011)."""

from __future__ import annotations

import threading
from collections import OrderedDict

from app.observability.events import Event

MAX_RUNS = 200


class InMemoryRunStore:
    """Implements the Observer protocol. A run is every event sharing one `trace_id`."""

    def __init__(self, max_runs: int = MAX_RUNS) -> None:
        self._max_runs = max_runs
        self._runs: OrderedDict[str, list[Event]] = OrderedDict()
        self._lock = threading.Lock()

    def emit(self, event: Event) -> None:
        with self._lock:
            run = self._runs.get(event.trace_id)
            if run is None:
                run = []
                self._runs[event.trace_id] = run
                while len(self._runs) > self._max_runs:
                    self._runs.popitem(last=False)  # evict the oldest run
            run.append(event)

    def get_run(self, trace_id: str) -> list[Event] | None:
        with self._lock:
            run = self._runs.get(trace_id)
            return list(run) if run is not None else None

    def runs_for_session(self, session_id: str) -> dict[str, list[Event]]:
        with self._lock:
            return {
                trace_id: list(events)
                for trace_id, events in self._runs.items()
                if any(e.session_id == session_id for e in events)
            }

    def all_events(self) -> list[Event]:
        with self._lock:
            return [e for events in self._runs.values() for e in events]

    def __len__(self) -> int:
        with self._lock:
            return len(self._runs)
