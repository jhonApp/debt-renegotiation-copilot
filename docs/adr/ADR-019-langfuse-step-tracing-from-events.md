# ADR-019 — Langfuse step-level tracing: a per-turn tree built from our own events

Status: Accepted · Date: 2026-12-09 · Extends: [ADR-015](ADR-015-observability-adapters.md), [ADR-011](ADR-011-own-observability-first.md)

## Context
ADR-015 made Langfuse a decorator over the `LLMClient`: one generation per `complete()`, metadata only, text with `LOG_PAYLOADS=true`, correlated to the run by trace id and nothing else. In the Langfuse UI a manager turn is therefore one loose generation with Input and Output empty. The graph nodes, MCP calls, retrieval, readiness rules and simulation exist only in our own events and in OpenTelemetry. The owner wants one Langfuse trace per turn that shows what the agent did in each step, with sessions grouping a conversation. ADR-011 and ADR-015 fixed "Langfuse wraps only the LLM call"; this ADR extends that boundary deliberately and does not reverse their privacy rules.

## Decision
- With `LANGFUSE_ENABLED=true` each turn becomes one trace `manager_turn`: trace id from `otel_trace_id` (as RF-10), `session_id` = the conversation id, `user_id` = pseudonymized manager id, tags (prompt version, llm mode, app), three scores on the trace (`readiness_status` CATEGORICAL, `tool_success` BOOLEAN, `analysis_accepted` BOOLEAN).
- The tree is built from our own events, not from SDK calls in the workers. A `LangfuseTraceObserver` joins the `CompositeObserver`; `WorkflowRunner` creates a per-turn bag in a `ContextVar`; the observer appends events, the decorator appends its generation, and at `run.end` a pure builder produces the tree (parent = smallest enclosing interval, start = `ts - duration_ms`). Readiness rules, scenarios and the result come from the final `DecisionResponse`.
- Events carry no text (`FORBIDDEN_KEYS`), so four one-line `note_step` hooks (runner, MCP client, RAG service) hand step inputs and outputs to the bag. They do nothing without a bag or with payloads off.
- The model generation moves into the tree, under the Analyzer step, through a recorder sink given to the existing decorator; no loose generation is created. The decorator, `GenerationRecord` and the RF-10 tests are unchanged.
- Payload policy: every observation always has a structured summary (ids pseudonymized, counts, codes, statuses; no amounts, no text). With `LOG_PAYLOADS=true` it adds the manager message, the model prompt and response, and sanitized MCP and RAG inputs and outputs. Chunk text never leaves in any mode. Every structure passes the `FORBIDDEN_KEYS` guard again before export.
- Failure isolation: building and sending are swallowed with one stderr line `observer.export_error <Class>`; the SDK exports in a batch; the end-of-turn flush runs in a daemon thread that is never joined on the response path (one at a time); shutdown keeps the 5 s bound. A request that fails before the runner (401, 403, 400) has no bag and no trace.
- No new dependency, setting or variable. `langfuse>=5,<6` stays. Flag off: no import, no bag, no observer, behaviour byte-identical.
- SDK evidence: the first step of the implementation is an offline signature test of the installed 5.3.0 for explicit start and end times, trace-level attributes and scores. If explicit start times are unavailable the sink falls back to retroactive OTel spans through the public `tracer_provider` argument, and then to emission-order timing with `duration_ms` in metadata. The path taken is appended to this ADR when known.

## Alternatives
- Live SDK spans inside each node: real nesting by call stack, but SDK calls in every worker and no way to open a span from an event that arrives at its end.
- A global map of events keyed by trace id: needs eviction and can mix turns; the contextvar bag does neither.
- Keeping the loose generation and linking it by trace id: the generation would not be nested under its step.
- A new setting for trace payloads: another switch to forget; the existing `LOG_PAYLOADS` already means "text may leave the process".
- A joined flush per turn: delivery is faster, but a slow Langfuse would delay the manager's response by up to 5 s.
- Tracing the 403 path: it would show denied attempts but needs a bag before authorization and adds a trace for requests that retrieved nothing; deferred.

## Consequences
- With the flag on, the Langfuse shape changes from one generation to a tree with the generation inside; ADR-015's "one generation `llm.complete` per call" now holds inside the Analyzer span.
- The tree appears when the turn ends. Parents come from time containment (integer milliseconds, 2 ms tolerance), not from the call stack, so an odd overlap could misplace a leaf.
- Rules and scenarios are point events at the end of their parent, built from the response, not timed spans.
- To read message and model text in Langfuse the owner sets `LOG_PAYLOADS=true` (local development only); with the default the Input and Output panels show structured summaries.
- The last turns before a shutdown may arrive a few seconds late; wrong host or keys still fail silently (ADR-015, Limits).
- Four small hooks now exist in business modules; each is a no-op unless tracing is on.
- A new major of the Langfuse SDK needs a check of this sink together with `LangfuseSink` (ADR-015) and the evals sink (ADR-018).
- Own events, the in-memory store, the OTel observer, the Go server and the RF-14 sync are not changed.

## Implementation note, 2026-12-09 (SDK evidence)
The offline signature test (`api/tests/observability/test_turn_trace.py::test_langfuse_sdk_supports_the_calls_of_the_trace_sink`, `langfuse` 5.3.0, no network) found:
- `Langfuse.start_observation` and `start_as_current_observation` have **no** start-time parameter, so the direct path is not available. `end(end_time=<ns>)` exists, `Langfuse(tracer_provider=...)` and `Langfuse(span_exporter=...)` exist, and the public observation classes (`LangfuseSpan`, `LangfuseTool`, `LangfuseRetriever`, `LangfuseEvent`, `LangfuseGeneration`) accept an `otel_span`.
- Trace-level `session_id`, `user_id`, `tags`, `trace_name` and `metadata` are set with the public `propagate_attributes(...)` context manager (there is no `update_trace`); `Langfuse.create_score(..., trace_id, data_type)` takes `CATEGORICAL` and `BOOLEAN`.
- Decision: the first fallback of this ADR is used. `LangfuseTraceSink` builds an OpenTelemetry `TracerProvider`, passes it to `Langfuse(tracer_provider=...)` (the SDK adds its exporter to it and leaves the global provider alone), creates the spans retroactively with `start_time = ts - duration_ms` from a tracer of the SDK's own scope that carries the project's public key (the SDK exports only those), wraps each in the matching public observation class, forces the trace id through a remote parent context, and ends them with `end_time = ts`. The client is built on the first turn, so building the observer has no side effect. The second fallback (emission-order timing) was not needed. A test over the installed SDK with an in-memory exporter proves the tree, the start and end times and the trace attributes (`test_real_sink_builds_retroactive_spans_with_the_installed_sdk`).
- Limits found while building it: (a) steps shorter than 1 ms are ambiguous for the containment rule, so the builder adds one necessary condition (a nested step cannot last longer than its parent) and a following instant step does not adopt an earlier one; sub-millisecond fakes can still misplace a leaf, real MCP, database and model steps last milliseconds; (b) a model call made outside a turn (no bag) is recorded as the loose generation of ADR-015, built on first use, so `wrap_llm` keeps its old behaviour there; (c) the model prompt is exported with `LOG_PAYLOADS=true` but the text of retrieved documents inside it is replaced by `[text omitted]`, so chunk text never leaves in any mode.
