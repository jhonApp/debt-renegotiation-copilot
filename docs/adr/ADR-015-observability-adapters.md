# ADR-015 — Observability adapters: OTel observer, Langfuse LLM decorator, optional extra

Status: Accepted · Date: 2026-12-07 · Extends: [ADR-011](ADR-011-own-observability-first.md)

## Context
ADR-011 made our own observability the default and left OpenTelemetry and Langfuse as optional adapters for the last wave, off by default, with Langfuse wrapping only the LLM call. RF-10 implements them. They must never change a run (result, latency beyond a bounded flush, privacy) and must not weigh on the default install.

## Decision
- **OpenTelemetry:** `OtelObserver` implements the existing `Observer` port. Each `Event` becomes one span, created retroactively (start = `ts` minus `duration_ms`, end = `ts`), so no worker changes. `run.start` opens the run's root span and `run.end` closes it. The app's `trace_id` maps to a 128-bit OTel trace id (a UUID as is, other text by truncated sha256) and is kept as `app.trace_id`. Export is OTLP/HTTP in batch; flush and shutdown wait at most 5 s.
- **Langfuse:** `LangfuseLLMClient` decorates `LLMClient` and records one generation per `complete()` through a small `GenerationSink` protocol (the SDK is isolated in `LangfuseSink`). It records metadata only (tokens, cost, duration, stop reason, retries, status, error code). Prompt and output text are added only with `LOG_PAYLOADS=true`. The inner result or error passes through unchanged; a sink failure is swallowed. Correlation uses a `contextvars` trace context set once per run.
- **Wiring:** two pure factories, `build_observer(settings, base)` and `wrap_llm(settings, client)`, return their input unchanged when the flag is off. The composition root (RF-09) calls them and calls `set_trace_context` once per run before the first LLM call.
- **Packaging:** the packages (`opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http`, `langfuse`) live in the optional extra `observability` and, so CI tests the adapters, in the dev group. They are imported lazily; a flag on with a missing package is a startup `ConfigError` with the hint `uv sync --extra observability`.
- **Privacy of egress:** only data already sanitized by `make_event` leaves the process, re-checked against `FORBIDDEN_KEYS`. `manager_id` and `customer_id` go out as the first 16 hex characters of their sha256. Failures are reported once to stderr with the exception class only.

## Alternatives
- Langfuse as an `Observer` fed by `llm.call` events: simpler wiring, but not "wrapping the LLM call" and with no per-call timing of its own.
- Live spans in the worker code: real nesting, but touches every worker.
- Core dependencies: a heavier default install for a feature that is off by default.
- Raw ids and prompts in external backends: easier debugging, but personal data and content would leave the process.

## Consequences
- Default install and default behavior are unchanged; both flags off means no import and no wrapper object.
- Spans are grouped by trace id and the run root, not by the real call stack.
- A Langfuse generation is recorded after the call, so its own duration is near zero; the real duration is in the `duration_ms` metadata.
- RF-09 must wire the factories and the trace context; until then the adapters are proven only by the hand-off tests of RF-10.
- The Langfuse SDK major version is pinned (`>=3,<6`); a new major needs a check of `LangfuseSink`.
- Dashboards, alerts, sampling, retention and Go-side tracing stay out of scope (ADR-011).
