"""Minimum metrics of docs/observability.md computed from the run store.

RAG metrics come from RF-06; token, LLM and guardrail metrics from RF-07 (events `llm.call`,
`guardrail.input` and `guardrail.output`).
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


def tokens_per_run(events: list[Event]) -> dict[str, Any]:
    """Input and output tokens of the `llm.call` events, summed per run (`trace_id`)."""
    per_run: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for e in events:
        if e.event == "llm.call" and e.status == "ok":
            per_run[e.trace_id][0] += int(e.data.get("input_tokens") or 0)
            per_run[e.trace_id][1] += int(e.data.get("output_tokens") or 0)
    runs = len(per_run)
    total_in = sum(v[0] for v in per_run.values())
    total_out = sum(v[1] for v in per_run.values())
    return {
        "runs": runs, "input_tokens": total_in, "output_tokens": total_out,
        "avg_input_per_run": total_in / runs if runs else 0.0,
        "avg_output_per_run": total_out / runs if runs else 0.0,
    }


def llm_rates(events: list[Event]) -> dict[str, Any]:
    """Error rate over `llm.call` events and retry rate (second attempts) over runs."""
    calls = [e for e in events if e.event == "llm.call"]
    errors = sum(1 for e in calls if e.status == "error")
    runs = {e.trace_id for e in calls}
    second = sum(1 for e in calls if e.data.get("attempt") == 2)
    transport = sum(int(e.data.get("retries") or 0) for e in calls)
    return {
        "calls": len(calls), "errors": errors,
        "error_rate": errors / len(calls) if calls else 0.0,
        "retry_rate": second / len(runs) if runs else 0.0,
        "transport_retries": transport,
    }


def guardrail_rates(events: list[Event]) -> dict[str, Any]:
    """Output rejection and invalid-reference rates, and chunks removed by the input guardrail."""
    outputs = [e for e in events if e.event == "guardrail.output"]
    rejected = sum(1 for e in outputs if e.data.get("outcome") == "fallback")
    bad_refs = sum(1 for e in outputs if int(e.data.get("invalid_evidence_refs") or 0) > 0)
    inputs = [e for e in events if e.event == "guardrail.input"]
    return {
        "output_checks": len(outputs),
        "output_rejection_rate": rejected / len(outputs) if outputs else 0.0,
        "invalid_reference_rate": bad_refs / len(outputs) if outputs else 0.0,
        "chunks_removed": sum(int(e.data.get("chunks_removed") or 0) for e in inputs),
        "chunks_budget_dropped": sum(int(e.data.get("chunks_budget_dropped") or 0) for e in inputs),
    }


def compute_metrics(store: InMemoryRunStore) -> dict[str, Any]:
    events = store.all_events()
    return {
        "runs": len(store),
        "runs_by_readiness_status": runs_by_readiness_status(events),
        "step_latency": step_latency(events),
        "mcp_error_rate": mcp_error_rate(events),
        "lock_conflicts": lock_conflicts(events),
        "rag_empty_rate": rag_empty_rate(events),
        "tokens_per_run": tokens_per_run(events),
        "llm": llm_rates(events),
        "guardrails": guardrail_rates(events),
        "dropped_keys": sum(e.dropped_keys for e in events),
    }
