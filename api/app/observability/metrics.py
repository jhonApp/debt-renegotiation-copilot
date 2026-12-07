"""Minimum metrics of docs/observability.md computed from the run store.

Token, guardrail and RAG metrics are added by RF-06 and RF-07 with their events.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any

from app.observability.events import Event
from app.observability.store import InMemoryRunStore


def percentile(sorted_values: list[int], pct: float) -> int:
    """Nearest-rank percentile of an already sorted, non-empty list."""
    rank = max(1, math.ceil(pct / 100 * len(sorted_values)))
    return sorted_values[rank - 1]


def runs_by_readiness_status(events: list[Event]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for e in events:
        if e.event == "run.end":
            counts[str(e.data.get("readiness_status", "UNKNOWN"))] += 1
    return dict(counts)


def step_latency(events: list[Event]) -> dict[str, dict[str, int]]:
    durations: dict[str, list[int]] = defaultdict(list)
    for e in events:
        if e.duration_ms is not None and not e.event.startswith("run."):
            durations[e.step].append(e.duration_ms)
    out: dict[str, dict[str, int]] = {}
    for step, values in durations.items():
        values.sort()
        out[step] = {"count": len(values), "p50_ms": percentile(values, 50),
                     "p95_ms": percentile(values, 95)}
    return out


def mcp_error_rate(events: list[Event]) -> dict[str, dict[str, Any]]:
    calls: Counter[str] = Counter()
    errors: Counter[str] = Counter()
    codes: dict[str, Counter[str]] = defaultdict(Counter)
    for e in events:
        if e.event != "mcp.call" or e.status == "retry":
            continue
        tool = str(e.data.get("tool", "unknown"))
        calls[tool] += 1
        if e.status == "error":
            errors[tool] += 1
            codes[tool][e.error_code or "UNKNOWN"] += 1
    return {
        tool: {
            "calls": calls[tool],
            "errors": errors[tool],
            "error_rate": errors[tool] / calls[tool],
            "by_code": dict(codes[tool]),
        }
        for tool in calls
    }


def rag_empty_rate(events: list[Event]) -> dict[str, Any]:
    searches = [e for e in events if e.event == "rag.search" and e.status == "ok"]
    empty = sum(1 for e in searches if e.data.get("empty") is True)
    return {
        "searches": len(searches),
        "empty": empty,
        "empty_rate": empty / len(searches) if searches else 0.0,
    }


def lock_conflicts(events: list[Event]) -> int:
    return sum(1 for e in events if e.event == "session.save" and e.data.get("conflict") is True)


def compute_metrics(store: InMemoryRunStore) -> dict[str, Any]:
    events = store.all_events()
    return {
        "runs": len(store),
        "runs_by_readiness_status": runs_by_readiness_status(events),
        "step_latency": step_latency(events),
        "mcp_error_rate": mcp_error_rate(events),
        "lock_conflicts": lock_conflicts(events),
        "rag_empty_rate": rag_empty_rate(events),
        "dropped_keys": sum(e.dropped_keys for e in events),
    }
