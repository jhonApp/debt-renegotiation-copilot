# ADR-011 — Own observability first; OpenTelemetry and Langfuse optional

Status: Accepted · Date: 2026-12-07

## Context
We need to answer concrete questions (where did it fail, were data fresh, is the LLM degrading) without extra infrastructure, and let the agent verify the system with the same data.

## Decision
- Python `Observer` interface; default implementation emits JSON Lines to stdout and keeps the last 200 runs in memory, exposed by `GET /debug/runs`, `GET /debug/runs/{trace_id}`, `GET /debug/metrics`.
- Go uses `slog` JSON with the same `trace_id`.
- OpenTelemetry and Langfuse are adapters implemented only in the last optional wave (RF-10), disabled by default (`OTEL_ENABLED=false`, `LANGFUSE_ENABLED=false`). Langfuse wraps only the LLM call.
- No content in events ([observability](../observability.md) §Privacy).

## Alternatives
- OTel/Langfuse from day one: infrastructure before questions are known.

## Consequences
- Zero external dependency for the demo.
- In-memory store is lost on restart and is for debugging only.
- Dashboards, alerts, sampling and retention are out of scope.
