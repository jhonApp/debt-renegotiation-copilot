"""Events of the Decision Worker (docs/observability.md). Keys carry counts, codes and flags only:
never message text, topic text or amounts."""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import replace
from typing import Any

from app.contracts import ReadinessResult, SimulationResult, SimulationStatus
from app.decision.investigation import TopicsOutcome
from app.decision.readiness_input import ReadinessInput
from app.decision.routing import Route
from app.observability import EventContext, Observer, make_event
from app.observability.events import sanitize


class DecisionEvents:
    """Emits the five run events with one correlation context."""

    def __init__(self, observer: Observer, ctx: EventContext) -> None:
        self._observer = observer
        self._ctx = ctx

    def _emit(
        self, event: str, outcome: str, data: dict[str, Any], start: float | None = None,
        error_code: str | None = None,
    ) -> None:
        # `status` is also a data key (readiness status), which `make_event` cannot take as a
        # keyword, so the data goes through the same guard and is attached afterwards.
        elapsed = None if start is None else int((time.perf_counter() - start) * 1000)
        base = make_event(
            self._ctx, event, event.split(".")[0], outcome, duration_ms=elapsed,
            error_code=error_code,
        )
        clean, dropped = sanitize(data)
        self._observer.emit(replace(base, data=clean, dropped_keys=dropped))

    def readiness(
        self, built: ReadinessInput, start: float, result: ReadinessResult | None,
        error_code: str | None = None,
    ) -> None:
        counts = {
            "conflicts_sent": built.conflicts_sent, "conflicts_dropped": built.conflicts_dropped,
        }
        if result is None:
            self._emit("readiness.result", "error", counts, start, error_code)
            return
        self._emit("readiness.result", "ok", {
            "status": result.status.value,
            "blocker_fields": [b.field for b in result.blockers],
            "resolutions": dict(Counter(b.resolution.value for b in result.blockers)),
            "resolved_contract": result.resolved_contract_id is not None, **counts,
        }, start)

    def routing(self, route: Route, result: ReadinessResult) -> None:
        self._emit("routing.decision", "ok", {
            "route": route.value, "readiness_status": result.status.value,
        })

    def investigation(self, outcome: TopicsOutcome) -> None:
        self._emit("investigation.result", "ok", {
            "topic_codes": [t.code for t in outcome.topics],
            "duplicates_removed": outcome.duplicates_removed,
            "unknown_blockers": outcome.unknown_blockers,
            "pending_blockers": len(outcome.pending_blockers),
        })

    def simulation(
        self, start: float, result: SimulationResult | None, error_code: str | None = None
    ) -> None:
        if result is None:
            self._emit("simulation.result", "error", {}, start, error_code)
            return
        self._emit("simulation.result", "ok", {
            "status": result.status.value,
            "scenario_count": len(result.scenarios),
            "fits_capacity": [s.fits_capacity for s in result.scenarios],
            "conditions_version": result.conditions_version,
            "stale": result.status is SimulationStatus.STALE_CONTEXT,
        }, start)

    def validation(self, violated: list[str]) -> None:
        outcome = "ok" if not violated else "error"
        data = {"valid": not violated, "violated_rules": violated}
        self._emit("response.validation", outcome, data)
