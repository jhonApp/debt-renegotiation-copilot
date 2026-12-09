# RF-16. Langfuse step-level tracing (optional): Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: medium · Status: Draft · Date: 2026-12-09

Complexity note: no endpoint, no database change, one external integration behind an existing flag, four new modules and four small hooks. It is `medium` (6 to 10 files of depth in Section 4). Sections 5 and 6 are short because there is no HTTP or storage change. The owner confirmed every default of the summary, including every `(inferred)` item, on 2026-12-09.

## 1. Technical Overview

**What.** With `LANGFUSE_ENABLED=true`, each manager turn (`POST /messages`) becomes one Langfuse trace that shows what the agent did in every step: a root observation `manager_turn` with the turn input and result, the Langfuse `session_id` set from the conversation, and a tree of child observations for every graph node, MCP tool call, retrieval, session load and save, guardrail, readiness rule, routing, investigation, simulation scenario and persist step, with the existing model generation nested under the Analyzer step. Three scores are attached to the trace. With the flag off nothing changes.

**Why (verified in the code).** `api/app/observability/langfuse_llm.py` (ADR-015) records one generation `llm.complete` per `LLMClient.complete()`, with `trace_context` set to the trace id only (no root, no parent, no session) and prompt and response text only with `LOG_PAYLOADS=true` (default `false`). The graph nodes, MCP calls, retrieval, readiness rules and simulation exist only in the project's own events (`api/app/observability/events.py`) and in OpenTelemetry. The owner therefore sees one generation with Input and Output `undefined`.

**Design in one paragraph.** A `LangfuseTraceObserver` joins the `CompositeObserver` when the flag is on. `WorkflowRunner` creates a per-turn `TurnBag` in a `ContextVar` (the pattern of `trace_context.py`). The observer appends every event of the turn to the bag; the model-call decorator appends its `GenerationRecord`; four one-line hooks append step inputs and outputs. At `run.end` a pure builder turns the bag into a tree (parents by interval containment, start = `ts - duration_ms`) and hands it to a `TraceSink`, whose real implementation is the only code that knows the Langfuse SDK call names. The own events, the in-memory store, the OTel observer and the RF-14 evals sync are not changed.

**Scope.**

**Included:**
- New modules in `api/app/observability/`: `turn_bag.py` (contextvar bag and `note_step`), `turn_trace.py` (records and the pure tree builder), `turn_summary.py` (per-step summaries, redaction, pseudonymization), `langfuse_trace.py` (`LangfuseTraceObserver`, `TraceSink`, `LangfuseTraceSink`, `TurnRecorderSink`).
- Hooks: `api/app/mcp_client/client.py::_call`, `api/app/rag/service.py::search`, `api/app/workflow/runner.py` (turn input, final response, bag lifecycle), `api/app/composition.py` (passes `trace_turns=settings.langfuse_enabled`). Each hook is a no-op without a bag or with payloads off.
- `build_observer` adds the trace observer when `langfuse_enabled`; `wrap_llm` gives the existing `LangfuseLLMClient` a `TurnRecorderSink` (no SDK call) so the generation is created inside the tree. Signatures stay compatible.
- Three trace scores: `readiness_status` (CATEGORICAL), `tool_success` (BOOLEAN), `analysis_accepted` (BOOLEAN).
- ADR-019 (extends ADR-015 and ADR-011), a new section of `docs/observability.md`, the live check.
- Consumes: from RF-10 the `Observer`/`CompositeObserver`, `GenerationRecord`, `LangfuseLLMClient`, `LangfuseSink` helpers (`FLUSH_TIMEOUT_S`, `_report_error` pattern), `set_trace_context`, `otel_trace_id`, `pseudonym`, `require_package`, `FORBIDDEN_KEYS`/`sanitize`, the `LANGFUSE_*` and `LOG_PAYLOADS` settings. From RF-09 the agent turn: `WorkflowRunner.run`, the two graph nodes and the events of the workers (RF-07, RF-08, RF-05, RF-06). No new `Settings` field.
- Provides: the Langfuse trace shape of Section 5 (no other feature consumes it); a score set for the later "dataset from a failed run" loop (docs/observability.md).
- Cross-cutting: security and privacy (same forbidden-key guard, pseudonymized ids, never a key), observability (events untouched), RF-10 conventions (lazy import, failures swallowed with an stderr class name).

**Deferred:** none.

**Excluded:** web, db, `mcp-server` (Go), `docker-compose.yml`, `pyproject.toml`, `uv.lock`, `.env.example` (no new variable); Go-side tracing (MCP calls are client-side spans); a trace for a request that fails before the runner (the 403 path has no bag, so no trace); document chunk text in any mode; an MCP response cache (none exists in `McpClient`); changes to `Event`, `Observer`, `LLMClient`, the in-memory store, `OtelObserver`, `evals/langfuse_sync.py` or `baseline.json`; sampling, dashboards, alerts, retention (ADR-011); a new CLI or environment flag; per-turn blocking flush.

**Requirements / Business Rules.**
- Flag: only `LANGFUSE_ENABLED=true` activates anything. Off: no import of `langfuse`, no bag, no observer, no recorder sink, the runner and the workers behave exactly as before, events and `/debug/runs` are identical.
- One trace per turn. Trace id = `f"{otel_trace_id(trace_id):032x}"` (same mapping as RF-10; the app trace id is kept as metadata `app_trace_id`). `session_id` = `str(request.session_id)` (a random UUID, already sent raw by RF-10). `user_id` = `pseudonym(manager_id)`. Tags: `prompt:ctx-analyzer-v2` (from `PROMPT_VERSION`), `llm_mode:<mode>` (from the model response, when a call happened), `app:debt-renegotiation-copilot`. Metadata: `app_trace_id`, `customer` (pseudonym), `context_version`. The Langfuse environment is not set by the app; the SDK reads `LANGFUSE_TRACING_ENVIRONMENT` (documented only).
- Span names and tree (every name is a real event or step of the code):

| Parent | Observation (type) | Source |
|---|---|---|
| root | `manager_turn` (span) | `run.start` / `run.end` |
| `manager_turn` | `node.context_intelligence` (span) | `node.context_intelligence` |
| `node.context_intelligence` | `session.load` (span) | `session.load` |
| | `mcp.call get_customer_context` (tool) | `mcp.call`, `data.tool` |
| | `rag.search` (retriever) | `rag.search` |
| | `context.validator` (event) | `context.validator` |
| | `guardrail.input` (event) | `guardrail.input` |
| | `analyzer` (span), one per attempt | `llm.call` |
| `analyzer` | `llm.complete` (generation) | `GenerationRecord` from the recorder sink |
| `node.context_intelligence` | `guardrail.output` (event), `session.save` (span) | same names |
| `manager_turn` | `node.decision` (span) | `node.decision` |
| `node.decision` | `readiness` (span) | `readiness.result` |
| `readiness` | `mcp.call validate_decision_readiness` (tool); one `rule.R<n>` (event) per rule | `mcp.call`; `response.readiness.rules` |
| `node.decision` | `routing` (event), `investigation` (event) | `routing.decision`, `investigation.result` |
| | `simulation` (span) | `simulation.result` |
| `simulation` | `mcp.call simulate_renegotiation` (tool); one `scenario.<condition_id>` (event) per scenario | `mcp.call`; `response.simulation.scenarios` |
| `node.decision` | `response.validation` (event), `persist.decision` (span) | same names |

- Parent rule: an observation's interval is `[ts - duration_ms, ts]` (events without duration are points at `ts`). The parent is the smallest enclosing interval, with a tolerance of 2 ms because durations are integer milliseconds (inferred). Ties break by emission order. An event that fits no node falls under `manager_turn`. `mcp.call` events with status `retry` become child events `retry` of the final call span (same tool and start); `retries` goes in metadata. Rules, scenarios, topic codes and the root result come from the final `DecisionResponse` held by the runner.
- Every observation carries `duration` (through its start and end times), `status` (level `ERROR` and `status_message` = error code when the event status is `error`), `error_code` in metadata, and an `input` and `output` object (policy below).
- Payload policy:

| Observation | `LOG_PAYLOADS=false` (input / output) | `LOG_PAYLOADS=true` adds |
|---|---|---|
| `manager_turn` | `{message_chars, customer, session}` / `{status, readiness_status, route, simulation_status, scenario_count, topic_codes, error_codes}` | input `{manager_message: <text>}` |
| `mcp.call` | `{tool}` / `{status, retries, error_code}` | sanitized request and response objects (ids pseudonymized) |
| `rag.search` | `{top_k, scope}` / `{doc_ids, scores, empty}` | `{query}` as input; never chunk text |
| `guardrail.*`, `context.validator`, `session.*`, `persist.decision`, `routing`, `investigation`, `response.validation` | event `data` as is (counts, codes, flags) | nothing more |
| `rule.R<n>` | `{rule_id}` / `{result}` | nothing more |
| `scenario.<id>` | `{condition_id}` / `{fits_capacity}` | `{term_months, installment_cents, total_cents}` |
| `llm.complete` | metadata only (provider, model, tokens, cost, stop reason, retries, attempt, prompt_version) | prompt and response text (as in ADR-015) |

  Amounts in cents appear only with payloads on. The text of a manager message and of a model call reaches the trace only through explicit fields; every dict goes through `sanitize` (drops `message`, `prompt`, `raw_output`, `document_text`, `content`, `payload`, `name`) and is re-checked against `FORBIDDEN_KEYS` before export. `manager_id` and `customer_id` values are replaced by `pseudonym(...)` wherever they appear.
- Scores on the trace: `readiness_status` CATEGORICAL (`READY`, `NOT_READY`, `ERROR`, `UNSUPPORTED`; `ERROR` also when the turn failed before a readiness result), `tool_success` BOOLEAN (every `mcp.call` of the turn ended `ok`), `analysis_accepted` BOOLEAN (the `guardrail.output` event has `outcome=accepted`; absent when no analyzer ran).
- Flush: the observer never joins a flush on the response path. At the end of a turn it starts at most one daemon flush thread (skipped when one is running). `shutdown_adapters` still flushes with the 5 s bound.

**Requirements / UX Flows.** No user interface. In the Langfuse UI a manager turn is one trace with the tree above; all turns of a conversation are one session. With payloads off the Input and Output panels show the structured summaries; to read the message and model text the owner sets `LOG_PAYLOADS=true` in the local `.env.local` (local development only, `docs/observability.md`).

**Error Handling.**

| Failure | Detection | Response | Logged |
|---|---|---|---|
| Flag on, package or keys missing | existing `require_package` and `load_settings` | startup `ConfigError` as in RF-10 | startup error |
| Tree building raises (bug, odd event) | `try/except Exception` in `LangfuseTraceObserver` | turn unaffected, nothing sent for that turn | `observer.export_error <Class>` on stderr, once per failure |
| SDK or backend raises or is slow | same, plus background export and daemon flush | response unchanged, no wait | same line |
| Wrong host or keys | not detectable (ADR-015, Limits) | silent by design | none; documented |
| Turn fails (MCP, LLM, node error) | `run.end` status `error` | the trace is still built, failing step and root marked `ERROR` with the code; the error propagates as today | none extra |
| Request fails before the runner (401, 403, 400) | no bag | no trace | none |
| No `run.end` reached (process cancelled) | bag is dropped with the task | no trace | none |

## 2. Architecture Impact

**Affected components:** `api/app/observability/` (4 new modules, `adapters.py`, `__init__.py`), `api/app/workflow/runner.py`, `api/app/mcp_client/client.py`, `api/app/rag/service.py`, `api/app/composition.py`, docs (`docs/observability.md`, ADR-019). No change in `Event`, workers' logic, `config.py`, Go, web or db.

```mermaid
flowchart LR
    Route["POST /messages"] --> Runner["WorkflowRunner.run"]
    Runner -->|"creates"| Bag["TurnBag (ContextVar)"]
    Runner --> Graph["LangGraph: two nodes"]
    Graph --> Workers["ContextWorker / DecisionWorker"]
    Workers -->|"emit(Event)"| Comp["CompositeObserver"]
    Comp --> Json["JsonLinesObserver and InMemoryRunStore"]
    Comp --> Otel["OtelObserver (optional)"]
    Comp --> TraceObs["LangfuseTraceObserver"]
    TraceObs -->|"append event"| Bag
    Workers -->|"complete()"| Llm["LangfuseLLMClient"]
    Llm -->|"GenerationRecord"| Rec["TurnRecorderSink"]
    Rec --> Bag
    Workers -->|"note_step (4 hooks)"| Bag
    Runner -->|"run.end"| TraceObs
    TraceObs --> Build["turn_trace: build tree"]
    Build --> Sink["LangfuseTraceSink"]
    Sink -->|"HTTPS, batch"| LF["Langfuse trace and scores"]
    Sink -. "error: stderr class only" .-> Runner
```

**Patterns followed:**
- Observer port, `CompositeObserver` swallowing member errors, retroactive timing from `ts` and `duration_ms`: `api/app/observability/observer.py`, `otel.py`.
- Contextvar correlation set once per run: `api/app/observability/trace_context.py`, `api/app/workflow/runner.py`.
- SDK isolated behind a small protocol, lazy import via `require_package`, bounded flush in a daemon thread, `_report_error` with the class only: `api/app/observability/langfuse_llm.py`, `adapters.py`.
- Pure factories returning their input when the flag is off: `build_observer`, `wrap_llm`.
- Forbidden-key guard and pseudonyms: `events.py::sanitize`, `trace_context.py::pseudonym`.
- Layering (ADR-009) and files under 400 lines; workers keep emitting events by their own code (`graph.py` docstring).
- Tests with fake sinks and `InMemoryRunStore`: `api/tests/observability/test_langfuse_llm.py`, `api/tests/workflow/test_run_events.py`; the live pattern of `api/tests/observability/test_langfuse_live.py`.

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Source of the tree | Subscribe to the project's own events and build the tree at `run.end` | Live SDK spans in every node | No SDK call in business code and real start times from `ts - duration_ms`; the tree appears after the turn ends and parents come from time containment, not the call stack |
| Step input and output | Per-turn `TurnBag` plus four `note_step` hooks | Put text in events | Events must never carry text (`FORBIDDEN_KEYS`, ADR-011); the hooks are no-ops unless a bag exists and payloads are on |
| Where the bag lives | `ContextVar` created by `WorkflowRunner` | Global map keyed by trace id | No eviction logic, no mixing of concurrent turns; the 403 path has no bag so it has no trace |
| Generation | Moves into the tree through `TurnRecorderSink` (decorator and `GenerationRecord` unchanged) | Keep the loose generation and link it by trace id | One generation under the Analyzer step, no duplicate; the shape differs from ADR-015 when the flag is on |
| Rules and scenarios | Built from the final `DecisionResponse` | New events in the Go server or the worker | Zero worker change; they appear as events at the end of their parent, not as timed spans |
| Payload policy | Always a structured summary; text only with `LOG_PAYLOADS=true`; never chunk text | Text always, or a new flag | Input and output are never `undefined`; the privacy rule of `docs/observability.md` holds; the owner sets one existing variable to read text |
| Scores | Three on the trace (`readiness_status`, `tool_success`, `analysis_accepted`) | None, or per-step scores | Dashboards and a later dataset-from-failure loop have a filter; per-step scores wait |
| Flush | Daemon thread without join at the end of a turn; 5 s bound at shutdown | Joined flush per turn | A slow Langfuse cannot delay the response; the last turns may be delivered a few seconds later |
| ADR | New ADR-019 extends ADR-015 and ADR-011; ADR-015 is not edited | Edit ADR-015 | Same precedent as ADR-018; `docs/observability.md` carries the pointer |
| SDK timing support | First step of Phase 1 is an offline signature test of the installed 5.3.0 | Assume `start_time` exists | See contingency below |

**SDK contingency (risk).** The `langfuse` 5.3.0 package was not installed where this spec was written, so the calls for start time, trace-level attributes and scores are `(inferred)` from the 5.x API and must be verified by the Phase 1 signature test (no network, `tracing_enabled=False`, like `test_langfuse_sink_matches_the_installed_sdk`). Names to verify: an explicit start time on `start_observation` or an `end(end_time=...)`; `session_id`, `user_id`, `tags` set on the trace (for example `update_trace` or `propagate_attributes`); `create_score` with `data_type`. If explicit start times are not available, fall back in this order: (1) the public `tracer_provider` argument of `Langfuse` with OTel spans created retroactively (the technique of `OtelObserver`); (2) keep emission-order timing and put `duration_ms` in metadata (the ADR-015 consequence). The choice is recorded in ADR-019 with the evidence.

**Assumptions.** `(owner)` was confirmed by the owner on 2026-12-09, together with every `(inferred)` item.
- `(owner)` Complete version now; optional, active only with `LANGFUSE_ENABLED=true`, byte-identical with the flag off; python api only; no new dependency; own events and RF-14 sync unchanged; hybrid design with the bag and four hooks; generation nested under the Analyzer; payload policy above; scores in scope; background flush; ADR-019 extends; 403 without trace; ADR-015 not edited; the `security` gate stays the owner's.
- (inferred) The tree is built at `run.end`; 2 ms containment tolerance; span names and observation types of the table; score names and types; the tags; `session_id` raw and `user_id` pseudonymized; at most one flush thread at a time; no chunk text in any mode; module names; the 12 criteria (the PRD has no Section 9, so they derive from the PRD row and the brief); no MCP cache exists (the "cache hit" of the brief is dropped); the SDK 5.3.0 call names of the contingency paragraph.
- Traceability: the PRD RF-16 row (Section 4) gives the behaviour; Section 5 (wave 6, dependencies RF-09 and RF-10) the order; Section 6 has no RF-16 exclusions, so the exclusions above come from the brief. `docs/adr/ADR-015-observability-adapters.md`, `ADR-018`, `docs/features/RF-10-*` and `RF-14-*` informed the conventions.

## 4. Component Overview

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/app/observability/turn_bag.py` | New | Per-turn collector | `TurnBag` (events, generations, notes, final response, `include_payloads`), `set_turn_bag`/`reset_turn_bag`/`current_turn_bag`, `note_step(key, input, output)` (no-op without bag or payloads) |
| `api/app/observability/turn_trace.py` | New | Pure tree builder | Records (`TurnRecord`, `ObservationRecord`, `ScoreRecord`), interval containment, retry folding, generation placement, rule and scenario children, scores; no SDK |
| `api/app/observability/turn_summary.py` | New | Summaries and redaction | Per-event input/output objects for both modes, `sanitize` re-check, pseudonymization of ids, text only with payloads |
| `api/app/observability/langfuse_trace.py` | New | Adapter | `LangfuseTraceObserver` (appends events, builds at `run.end`, swallows errors), `TraceSink` protocol, `LangfuseTraceSink` (only SDK code), `TurnRecorderSink` (`GenerationSink` that appends to the bag), background flush |
| `api/app/observability/adapters.py` | Modified | Factories | `build_observer` adds the trace observer when `langfuse_enabled`; `wrap_llm` uses `TurnRecorderSink`; shutdown flushes the trace sink |
| `api/app/observability/__init__.py` | Modified | Exports | Export the bag helpers |
| `api/app/workflow/runner.py` | Modified | Turn lifecycle | Optional `trace_turns` argument; create and reset the bag; note the manager message and the final response; behaviour unchanged when off |
| `api/app/mcp_client/client.py` | Modified | Hook | One `note_step` call in `_call` with the tool, the validated arguments and the result |
| `api/app/rag/service.py` | Modified | Hook | One `note_step` call in `search` with the query and `doc_ids` |
| `api/app/composition.py` | Modified | Wiring | Pass `trace_turns=settings.langfuse_enabled` to `WorkflowRunner` |
| `api/tests/observability/trace_support.py` | New | Test support | `FakeTraceSink`, event and response factories, forbidden-key scanner |
| `api/tests/observability/test_turn_trace.py` | New | Builder tests | Tree, parents, tolerance, retries, generation, rules, scenarios, scores, SDK signature test |
| `api/tests/observability/test_langfuse_trace_observer.py` | New | Adapter tests | Flag off identity, wiring, ids and session, failures, flush, concurrency |
| `api/tests/observability/test_langfuse_trace_privacy.py` | New | Privacy tests | Both payload modes, forbidden keys, pseudonyms, no key, no chunk text |
| `api/tests/observability/test_langfuse_trace_handoff.py` | New | Hand-off | Real `ContextWorker`, `DecisionWorker`, runner and graph with fakes, fake sink |
| `api/tests/observability/test_langfuse_trace_live.py` | New | Live check | Owner-approved run against Langfuse US, skipped by default |
| `api/tests/observability/test_adapters_factory.py` | Modified (add only) | Factory tests | Flag off returns the inputs unchanged; flag on adds the trace observer |
| `api/tests/workflow/test_run_events.py` | Modified (add only) | Runner tests | Events identical with `trace_turns` on and off |
| `docs/adr/ADR-019-langfuse-step-tracing-from-events.md` | New | Decision record | Section 3 |
| `docs/observability.md` | Modified | Documentation | New section, corrected "Langfuse wraps only the LLM call" line |
| `docs/STATUS.md` | Modified | Status | Row RF-16 |

No change in `pyproject.toml`, `uv.lock`, `.env.example`, `docker-compose.yml`, `api/app/config.py`, `api/evals/`, `web/`, `db/` or `mcp-server/`.

## 5. API Contracts

No HTTP endpoint. Contracts: the Python interfaces and what is written to Langfuse.

```python
class TraceSink(Protocol):
    def record_turn(self, turn: TurnRecord) -> None: ...
    def flush(self, timeout_s: float) -> None: ...

def build_turn(bag: TurnBag, include_payloads: bool) -> TurnRecord       # pure
def note_step(key: str, input: object, output: object) -> None          # no-op without bag
```

**Trace written** (payloads off; ids are pseudonyms, the session is a random UUID; values are placeholders of the shape):

```json
{"trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","name":"manager_turn",
 "session_id":"8a1c0e0e-5b5f-4a58-9c8e-0a3f6f7c1d11","user_id":"3f1b9c0d2a7e4c55",
 "tags":["prompt:ctx-analyzer-v2","llm_mode:recorded","app:debt-renegotiation-copilot"],
 "metadata":{"app_trace_id":"t-1","customer":"9d2e1f6a0b3c4d58","context_version":2},
 "input":{"message_chars":42,"customer":"9d2e1f6a0b3c4d58","session":"8a1c0e0e-5b5f-4a58-9c8e-0a3f6f7c1d11"},
 "output":{"status":"ok","readiness_status":"READY","route":"SIMULATE","simulation_status":"SUCCESS",
           "scenario_count":2,"topic_codes":[],"error_codes":[]},
 "observations":[
  {"name":"node.context_intelligence","type":"span","parent":"manager_turn","duration_ms":812,"status":"ok"},
  {"name":"mcp.call get_customer_context","type":"tool","parent":"node.context_intelligence",
   "input":{"tool":"get_customer_context"},"output":{"status":"ok","retries":0}},
  {"name":"analyzer","type":"span","parent":"node.context_intelligence","metadata":{"attempt":1}},
  {"name":"llm.complete","type":"generation","parent":"analyzer","model":"m","usage":{"input":900,"output":120},
   "cost_usd":0.0004,"metadata":{"stop_reason":"stop","retries":0}},
  {"name":"rule.R1","type":"event","parent":"readiness","output":{"result":"PASS"}}],
 "scores":[{"name":"readiness_status","value":"READY","data_type":"CATEGORICAL"},
           {"name":"tool_success","value":true,"data_type":"BOOLEAN"},
           {"name":"analysis_accepted","value":true,"data_type":"BOOLEAN"}]}
```

A failed MCP call shows the span with level `ERROR`, `status_message` = the code (for example `MCP_TIMEOUT`) and `retries` in metadata. Errors raised by the code stay the existing `AppError` family; this feature adds none (adapter failures are swallowed).

## 6. Data Model

No database or file-format change. The in-memory `TurnBag` lives for one turn and is dropped by the contextvar reset. The Langfuse-side shape is Section 5. The `events.py` `Event` schema is unchanged.

## 7. Testing Strategy

Acceptance criteria (derived, see Section 3). Unit tests use a `FakeTraceSink` or a fake Langfuse client and run offline without credentials, so `make test` and CI never touch the network. Existing tests are not weakened; the two edited files only gain tests.

| AC | Criterion | Proof | Tests |
|---|---|---|---|
| AC-1 | Flag off: no `langfuse` import, no bag, no trace observer, no recorder sink; `build_observer` and `wrap_llm` return their input; runner and worker events and the response are identical; the existing api tests pass unedited | fake | `api/tests/observability/test_langfuse_trace_observer.py::test_flag_off_builds_nothing_and_imports_nothing`; `api/tests/observability/test_adapters_factory.py::test_flag_off_returns_inputs_unchanged`; `api/tests/workflow/test_run_events.py::test_events_identical_with_trace_turns_on_and_off` |
| AC-2 | One trace per turn: name `manager_turn`, trace id from `otel_trace_id`, `session_id`, `user_id` pseudonym, the three tags, metadata, root input and output summaries | fake | `api/tests/observability/test_langfuse_trace_observer.py::test_one_trace_per_turn_with_ids_session_and_tags`; `api/tests/observability/test_turn_trace.py::test_root_input_and_output_summaries` |
| AC-3 | Tree: each node, `session.load`, MCP calls, `rag.search`, validator, guardrails, readiness with rules, routing, investigation, simulation with scenarios, `response.validation`, `persist.decision`, with the parents of Section 1, durations, status and error code; retries folded into the call | fake | `api/tests/observability/test_turn_trace.py::test_tree_shape_and_parent_links`, `::test_start_is_ts_minus_duration`, `::test_containment_tolerance_two_ms`, `::test_retry_events_folded_under_the_call`, `::test_rules_and_scenarios_from_the_response` |
| AC-4 | The model generation sits under the Analyzer span (one per attempt) with model, tokens, cost, stop reason; no loose generation | fake | `api/tests/observability/test_turn_trace.py::test_generation_nested_under_analyzer_per_attempt`; `api/tests/observability/test_langfuse_trace_observer.py::test_recorder_sink_makes_no_sdk_call` |
| AC-5 | `LOG_PAYLOADS=false`: no message, prompt or model text, no `FORBIDDEN_KEYS` in any field, ids pseudonymized, no amounts in cents, Input and Output present on every observation | fake | `api/tests/observability/test_langfuse_trace_privacy.py::test_payloads_off_has_no_text_amounts_or_forbidden_keys`, `::test_ids_are_pseudonymized`, `::test_every_observation_has_a_summary` |
| AC-6 | `LOG_PAYLOADS=true`: root `manager_message`, generation text, sanitized MCP and RAG inputs and outputs, scenario amounts; no chunk text, no key | fake | `api/tests/observability/test_langfuse_trace_privacy.py::test_payloads_on_adds_sanitized_text`, `::test_chunk_text_never_sent`, `::test_no_key_or_secret_in_any_field` |
| AC-7 | A failed turn (MCP error, LLM error, node error) still produces a trace with level ERROR and the code on the failing step and the root; the error still propagates | fake | `api/tests/observability/test_turn_trace.py::test_failed_mcp_call_marks_step_and_root`, `::test_llm_error_and_fallback_turn`; `api/tests/observability/test_langfuse_trace_observer.py::test_node_error_is_traced_and_reraised` |
| AC-8 | A failing builder or sink never changes the response; one `observer.export_error <Class>` line without message text; the flush is not joined on the response path and only one flush thread runs | fake | `api/tests/observability/test_langfuse_trace_observer.py::test_failing_sink_never_changes_the_response`, `::test_builder_error_is_swallowed`, `::test_flush_runs_in_background_without_join`, `::test_only_one_flush_thread_at_a_time` |
| AC-9 | The three scores are attached with the right names, types and values (`readiness_status` for each status, `tool_success`, `analysis_accepted`) | fake | `api/tests/observability/test_turn_trace.py::test_scores_for_each_readiness_status`, `::test_tool_success_false_on_any_failed_call`, `::test_analysis_accepted_absent_without_analyzer` |
| AC-10 | Concurrent turns produce separate traces; the own events, `/debug/runs` and the RF-14 sync are unchanged (the existing tests stay green) | fake | `api/tests/observability/test_langfuse_trace_observer.py::test_concurrent_turns_do_not_mix`; existing suites `api/tests/http/test_debug.py`, `api/tests/test_eval_langfuse_sync.py`, `api/tests/test_eval_langfuse_cli.py` run unedited |
| AC-11 | Hand-off: a turn run by the real runner, graph, `ContextWorker` and `DecisionWorker` (fake MCP, RAG, sessions and LLM) reaches the fake sink with the complete tree, one session id and the generation under the Analyzer | fake | `api/tests/observability/test_langfuse_trace_handoff.py::test_real_workers_turn_reaches_the_sink_with_the_full_tree`, `::test_not_ready_turn_has_investigation_and_no_simulation` |
| AC-12 | A real turn shape sent to Langfuse US is fetched back and has the tree, session, user and scores | live | `api/tests/observability/test_langfuse_trace_live.py::test_live_trace_tree_in_langfuse` |

The PRD has no Section 9, so no cross-feature criterion names RF-16. AC-11 is the hand-off test of this consumer of RF-09 and RF-10: it drives the real turn into the adapter and asserts the tree without mocking the observer or event contract. Provider side (RF-09, RF-10): covered by their own tests.

**SDK signature test (first test of Phase 1).** `api/tests/observability/test_turn_trace.py::test_langfuse_sdk_supports_the_calls_of_the_trace_sink` inspects the installed `langfuse` (no network, `tracing_enabled=False`) for the calls named in the Section 3 contingency. Its result picks the timing path and is recorded in ADR-019.

**Live check.** `api/tests/observability/test_langfuse_trace_live.py::test_live_trace_tree_in_langfuse`.
- Skipped unless `LIVE_APPROVED=1` and `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` are in the process environment (the owner's US project, `https://us.cloud.langfuse.com`). It never reads `.env.local`, never reads or prints a key, and the plan does not run it.
- It builds a `LangfuseTraceObserver` with the real `LangfuseTraceSink` and replays a recorded, sanitized fixture of one turn's events plus a recorded model response (`api/tests/observability/fixtures/turn_events.json`, fictional dataset). No model call, cost US$ 0, so the cost cap is not applicable.
- After a bounded flush it fetches the observations of the trace through the Langfuse REST API (`GET /api/public/v2/observations?traceId=...`, as ADR-015 records; the v3 traces API was removed) and the scores, and asserts: the names and parent links of Section 1 are present, the generation is under `analyzer`, `session_id` and `user_id` are set, the three scores exist, no `FORBIDDEN_KEYS` field, and text fields are empty with payloads off. Assertions are on shape, never exact text.
- How the owner runs it (as with the RF-14 sync): copy `api/app` and `api/tests/observability` into the running api container with `docker cp` (the image must have the extra `observability`), then run the test with the container's own environment (`LIVE_APPROVED=1` added on the command line), printing only the trace id, the observation names, counts and the Langfuse URL, never a key. Evidence to show: trace id, session id, the list of observation names with parents, the score names. Live status: `pending` until the owner runs it.

**Verification script:** not applicable. No criterion depends on the DOM; the Langfuse UI is not part of the acceptance, and the live check reads the tree through the API.

**Test data and fixtures.** Event lists and `DecisionResponse` objects built in `trace_support.py` from the real contracts (`app/contracts`); the fixture `fixtures/turn_events.json` for the live check; the fakes of `api/tests/http/fakes.py` and the worker fakes already used by `api/tests/observability/test_adapters_handoff.py` (names to confirm when implementing); sentinel secrets built in the test.

**Not tested here:** the Langfuse SDK internals and the Langfuse UI; delivery with a wrong host or keys (silent by design, ADR-015); the Go server (no trace of its own); the 403 path (no trace by decision).
