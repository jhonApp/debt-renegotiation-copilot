# RF-10. Observability adapters (optional): Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: medium · Status: Draft · Date: 2026-12-07

## 1. Technical Overview

**What.** Two optional, off-by-default adapters on top of the observability built in RF-05 and RF-07 (ADR-011): an `OtelObserver` that implements the existing `Observer` port and exports every event as an OpenTelemetry span over OTLP/HTTP, and a `LangfuseLLMClient` that decorates the `LLMClient` port (RF-07) and records one Langfuse generation per `complete()` call. Two pure factories, `build_observer(settings, base)` and `wrap_llm(settings, client)`, return their input unchanged when the flags are off. All new packages live in an optional extra `observability`, imported lazily.

**Why.** The in-memory store and JSON Lines cover the questions of the demo (docs/observability.md). Some reviewers want to see the same runs in a standard trace backend (OpenTelemetry) and the LLM cost and latency in an LLM tool (Langfuse). ADR-011 fixed the timing (last optional wave) and the boundary (Langfuse wraps only the LLM call; no content in events). The adapters must never change a run: not its result, not its latency beyond a bounded flush, not its privacy guarantees.

**Scope.**

**Included:**
- `OtelObserver`: one span per `Event`, trace mapping, error status, `app.*` attributes, OTLP/HTTP batch export.
- `LangfuseLLMClient`: decorator over any `LLMClient`; metadata-only generations; text only with `LOG_PAYLOADS=true`; trace correlation through a `contextvars` trace context.
- Factories `build_observer` and `wrap_llm` (RF-09 calls them, see Hand-off); `ConfigError` for missing settings or missing package.
- Settings and `.env.example` entries; the optional extra and the dev-group copy of the packages; ADR-015; an "Adapters" section in docs/observability.md.
- Pseudonymization: `manager_id` and `customer_id` go to external backends as truncated sha256 hashes.
- Consumes (RF-05, RF-07): `Observer.emit(Event)` with the common fields and `data` dict of `app/observability/events.py`; the `llm.call` fields; `LLMClient.complete(LLMRequest) -> LLMResponse` (`provider`, `model`, `input_tokens`, `output_tokens`, `cost_usd`, `stop_reason`, `retries`).
- Provides (to RF-09 and later): `build_observer`, `wrap_llm`, `set_trace_context` / `reset_trace_context` (contextvar of `EventContext`), and the new `Settings` fields.

**Hand-off (owner decision, updated 2026-12-08: the wiring lives in RF-10).** RF-09 is merged and its spec is not edited; this feature does the wiring that RF-09's spec left to it: (a) `build_deps` in `api/app/composition.py` builds its observer as `build_observer(settings, CompositeObserver(log, store))`; (b) it builds its LLM client as `wrap_llm(settings, <OpenRouterClient or LlmUnavailable>)`; (c) `WorkflowRunner.run` calls `set_trace_context(ctx)` before `run.start` and `reset_trace_context(token)` in a `finally`; (d) `Deps` gets an optional `shutdown` tuple (default empty) that the app lifespan runs after the pools close, each bounded at 5 s, calling `shutdown_adapters(observer, llm)` (OtelObserver `shutdown`, LangfuseLLMClient `flush`). Files touched outside the adapters: `api/app/composition.py`, `api/app/workflow/runner.py`, `api/app/http/app.py`, `api/app/http/deps.py`, `api/app/observability/observer.py` (`CompositeObserver.members`). AC-9 is proven end to end by `test_adapters_wiring.py` (`build_deps` with both flags on, real graph and `ContextWorker`).

**Merge order.** RF-10 merges after RF-09 and RF-12 (wave 5). It then rebases on `main`, regenerates `api/uv.lock` with `uv lock` instead of merging it by hand, and keeps both sides in `config.py`, `.env.example` and `pyproject.toml`.

**Excluded:** Go-side OpenTelemetry (Go keeps `slog`); metrics or log export; sampling, dashboards, alert rules, retention (ADR-011 out of scope); a compose service for a collector or Langfuse; Langfuse for anything but the LLM call; prompt or output capture by default; any change to `Observer`, `Event`, `LLMClient` or the worker code; any migration; any Go change.

**Requirements / Business Rules.**
- Defaults: `OTEL_ENABLED=false`, `LANGFUSE_ENABLED=false`. Off means no import of the optional packages and no wrapper object.
- A flag on with a missing required value is a startup `ConfigError`. A flag on with the package missing is a `ConfigError` with an install hint (`uv sync --extra observability`).
- Adapters never raise from `emit` or `complete` because of their backend; the inner `LLMClient` result or error passes through untouched.
- Export is asynchronous (batch); flush and shutdown wait at most 5 s (inferred).
- External payloads carry only what `make_event` already sanitized, re-sanitized with `FORBIDDEN_KEYS`.

**Requirements / UX Flows.** None: no user interface (RF-11 may show the debug timeline from the in-memory store, not from these adapters).

**Error Handling.**

| Failure | Detection | Response | Logged |
|---|---|---|---|
| Flag on, endpoint or keys missing | `load_settings` | `ConfigError` naming the variable, never the value | startup error |
| Flag on, package not installed | lazy import in factory | `ConfigError` with install hint | startup error |
| OTLP endpoint down or slow | exporter error in the batch thread | spans dropped, run unaffected | one `observer.export_error` stderr line without content (inferred) |
| Langfuse down or rejects | exception in the sink | swallowed; inner response returned | same, once per failure |
| Inner `LLMClient` raises `AppError` | `except AppError` in the wrapper | generation recorded with status ERROR and code, error re-raised unchanged | none extra |
| Trace context not set | contextvar default | generation recorded untraced | none |

## 2. Architecture Impact

**Affected components:** `api/app/observability/` (new modules, `__init__.py` exports), `api/app/config.py`, `api/pyproject.toml`, `api/uv.lock`, `.env.example`, `docs/observability.md`, `docs/adr/`. No worker code changes.

```mermaid
flowchart LR
    Worker["ContextWorker / DecisionWorker"] -->|"emit(Event)"| Obs["build_observer result"]
    Obs --> Json["JsonLinesObserver"]
    Obs --> Store["InMemoryRunStore"]
    Obs --> Otel["OtelObserver"]
    Otel -->|"OTLP/HTTP spans"| Collector["OTLP endpoint"]
    Worker --> Analyzer["Analyzer"]
    Analyzer -->|"complete(LLMRequest)"| Wrap["LangfuseLLMClient"]
    Wrap --> Inner["OpenRouterClient"]
    Wrap -->|"generation metadata"| Sink["LangfuseSink"]
    Sink --> Lf["Langfuse"]
    Ctx["trace_context contextvar"] -.-> Wrap
```

**Patterns followed:**
- Protocol ports with adapters wired only in a composition root (ADR-009; `observer.py`, `llm/client.py`).
- Observers never raise (`JsonLinesObserver`, `CompositeObserver` in `observer.py`).
- Content-key guard `sanitize`/`FORBIDDEN_KEYS` (`events.py`).
- Frozen `Settings` with typed helpers and a secret-free `__repr__` (`config.py`); `ConfigError` for bad configuration (`errors.py`).
- Adapter takes injectable collaborators for tests (`OpenRouterClient(transport=...)`); here the sink and the exporter are injected.
- `ruff` + `mypy --strict` over `app`, enforced by `api/tests/test_quality.py`.

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Langfuse integration | Decorator over `LLMClient` (owner-confirmed) | `LangfuseObserver` fed by `llm.call` events | Literal "wraps the LLM call" and per-call timing, at the cost of a contextvar for correlation |
| OTel mapping | One span per event, start = `ts` - `duration_ms` (retroactive) | Live spans around each step in worker code | Zero change in workers; spans are not nested by real call stack, only by `trace_id` and `run.*` root |
| Trace id | UUID to its 128-bit hex; else truncated sha256; original as `app.trace_id` | Require UUID trace ids | Works with `X-Trace-Id` free text; trace ids differ from the app's string |
| Payloads | Metadata only; text only with `LOG_PAYLOADS=true` | Always send prompts | Less debugging detail, no content egress by default |
| External ids | Truncated sha256 of `manager_id` and `customer_id` | Raw ids | Backends cannot join on raw ids; no personal ids leave the process |
| Packaging | Extra `observability` plus the same packages in the dev group, lazy imports | Core dependencies | Default install stays lean; CI (`uv sync --frozen`, dev group) still tests the adapters without a workflow change |
| Langfuse SDK use | Behind a small `GenerationSink` protocol with a real `LangfuseSink` | Call the SDK inside the wrapper | One more class; tests need no network and the SDK version risk is isolated |
| Wiring | Factories only; RF-09 calls them | RF-10 edits the composition root | RF-10 cannot show end-to-end wiring itself; the hand-off test stands in |

**Assumptions:**
- (inferred) Python 3.12 and the existing stack; OTel packages `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http` and `langfuse` (`langfuse>=5,<6`: the sink uses `start_observation` and `base_url`, which exist from 5.x; `uv.lock` records the exact version). The Langfuse SDK call names are confirmed against the installed version at implementation.
- (inferred) Flush and shutdown timeout is 5 s; batch export interval is the SDK default.
- (inferred) Span and generation names: span name = `event`; generation name = `llm.complete`.
- (inferred) `otel_service_name` defaults to `debt-renegotiation-copilot-api`; `langfuse_host` defaults to `https://cloud.langfuse.com`.
- (inferred) The pseudonym is the first 16 hex characters of sha256 of the id.
- (inferred) The adapters log their own export failures to stderr, once per failure, with the exception class only.
- (inferred) The contextvar carries an `EventContext`; RF-09 or the workers set it per run. Unset means an untraced generation.
- (inferred) No Go-side tracing, no metrics or logs export, no sampling (ADR-011).
- (inferred) The owner supplies the OTLP endpoint and the Langfuse project; RF-10 adds no compose service.
- (inferred) The PRD has no acceptance criteria for RF-10; AC-1..AC-10 below were proposed and confirmed by the owner.

**PRD traceability:** PRD §4 and §5 (RF-10 scope, wave 5, depends on RF-05 events and RF-07 LLM call) -> Section 1; RF-05 and RF-07 specs and code -> Consumes; ADR-011 and docs/observability.md -> flags, Langfuse boundary, privacy, out of scope; ADR-009 -> wiring; `config.py` patterns -> settings.

**ADR candidate:** ADR-015 "Observability adapters: OTel observer, Langfuse LLM decorator, optional extra". It extends ADR-011 (does not reverse it) and records the decisions of the table above. Written in the last phase.

## 4. Component Overview

### Backend (api/app)

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/app/observability/trace_context.py` | New | Correlation helpers | `set_trace_context` / `reset_trace_context` over a `ContextVar[EventContext | None]`; `pseudonym(id)`; `otel_trace_id(trace_id)` |
| `api/app/observability/otel.py` | New | OTel adapter | `OtelObserver.emit`: event to span, attributes, error status, `flush`/`shutdown`; `build_exporter(settings)` |
| `api/app/observability/langfuse_llm.py` | New | Langfuse adapter | `GenerationSink` protocol, `LangfuseSink` (SDK), `LangfuseLLMClient.complete` decorator |
| `api/app/observability/adapters.py` | New | Factories | `build_observer`, `wrap_llm`, lazy-import helper raising `ConfigError` |
| `api/app/observability/__init__.py` | Modified | Exports | Add the new public names |
| `api/app/config.py` | Modified | Settings | Seven new fields, validation, secrets out of `__repr__` |
| `api/pyproject.toml` | Modified | Packaging | Extra `observability`; same packages in dev group |
| `api/uv.lock` | Modified | Lock | Regenerated with `uv lock` |
| `.env.example` | Modified | Env docs | Endpoint, service name, host and key variables inside the Observability block |

### Documentation

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `docs/adr/ADR-015-observability-adapters.md` | New | Decision record | Adapter design, extras, privacy of external egress |
| `docs/observability.md` | Modified | Adapter docs | "Adapters" section: flags, variables, what is sent and what never is |

### Tests (api/tests/observability)

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/tests/observability/test_adapters_factory.py` | New | AC-1, AC-8 | Off means identity and no import; missing package gives `ConfigError` |
| `api/tests/observability/test_otel_observer.py` | New | AC-2, AC-3, AC-5 | Span mapping with `InMemorySpanExporter`; error status; failing exporter |
| `api/tests/observability/test_langfuse_llm.py` | New | AC-4, AC-5 | Decorator behavior with a fake sink |
| `api/tests/observability/test_adapters_privacy.py` | New | AC-6 | No forbidden keys, hashed ids, payload flag |
| `api/tests/observability/test_adapters_handoff.py` | New | AC-9 | Real worker run reaches both adapters |
| `api/tests/observability/test_trace_context.py` | New | Helpers | Trace id mapping, pseudonym, contextvar isolation |
| `api/tests/observability/test_langfuse_live.py` | New | Live check | One real call through the wrapper |
| `api/tests/test_config.py` | Modified | AC-7 | New settings validation and `repr` |

## 5. API Contracts

No HTTP endpoint. Public Python interfaces (signatures only):

```python
# app/observability/adapters.py
def build_observer(settings: Settings, base: Observer) -> Observer: ...
def wrap_llm(settings: Settings, client: LLMClient) -> LLMClient: ...

# app/observability/trace_context.py
def set_trace_context(ctx: EventContext) -> Token[EventContext | None]: ...
def reset_trace_context(token: Token[EventContext | None]) -> None: ...
def pseudonym(value: str | None) -> str | None: ...
def otel_trace_id(trace_id: str) -> int: ...

# app/observability/langfuse_llm.py
class GenerationSink(Protocol):
    def record(self, generation: GenerationRecord) -> None: ...
    def flush(self, timeout_s: float) -> None: ...

class LangfuseLLMClient:                      # implements LLMClient
    provider: str; model: str                 # copied from the inner client
    def __init__(self, inner: LLMClient, sink: GenerationSink, *, include_text: bool) -> None: ...
    async def complete(self, request: LLMRequest) -> LLMResponse: ...
```

Settings (all optional at load; validated when the flag is true):

| Variable | Setting | Default | Rule |
|---|---|---|---|
| `OTEL_ENABLED` | `otel_enabled` | `false` | boolean |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `otel_exporter_otlp_endpoint` | none | required when enabled; `http(s)://` |
| `OTEL_SERVICE_NAME` | `otel_service_name` | `debt-renegotiation-copilot-api` (inferred) | non-empty |
| `LANGFUSE_ENABLED` | `langfuse_enabled` | `false` | boolean |
| `LANGFUSE_HOST` | `langfuse_host` | `https://cloud.langfuse.com` (inferred) | `http(s)://` |
| `LANGFUSE_PUBLIC_KEY` | `langfuse_public_key` | none | required when enabled |
| `LANGFUSE_SECRET_KEY` | `langfuse_secret_key` | none | required when enabled; never in `repr` |

Generation record sent to the sink (metadata only):

```json
{
  "name": "llm.complete",
  "trace_id": "tr-1", "session_id": "s-1",
  "provider": "openrouter", "model": "vendor/model",
  "input_tokens": 812, "output_tokens": 143, "cost_usd": 0.00032,
  "duration_ms": 1840, "stop_reason": "end", "retries": 0,
  "status": "ok", "error_code": null
}
```

Span attributes (example for an `mcp.call` error event): `app.trace_id`, `app.event="mcp.call"`, `app.step`, `app.status="error"`, `app.error_code="MCP_TIMEOUT"`, `app.session_id`, `app.context_version`, `app.manager_id=<pseudonym>`, `app.customer_id=<pseudonym>`, `app.data.tool="get_customer_context"`.

## 6. Data Model

Not applicable: no table, column, migration or persisted state. The adapters are stateless; the in-memory store of RF-05 is unchanged.

## 7. Testing Strategy

### Acceptance criteria and tests

| AC | Criterion | Test (file::function) | Proof |
|---|---|---|---|
| AC-1 | Both flags false: `build_observer`/`wrap_llm` return inputs unchanged; no optional package imported | `test_adapters_factory.py::test_flags_off_return_inputs_and_import_nothing` | fake |
| AC-2 | Every event type maps to a span with trace mapping, duration, common attributes | `test_otel_observer.py::test_every_event_type_becomes_a_span`, `::test_trace_id_mapping_uuid_and_free_text`, `::test_span_duration_and_attributes` | fake |
| AC-3 | Error event sets ERROR status and `error_code`; `run.start`/`run.end` form the root | `test_otel_observer.py::test_error_event_sets_span_error_status`, `::test_run_events_form_the_root` | fake |
| AC-4 | One generation per `complete()` with metadata; response and inner error unchanged | `test_langfuse_llm.py::test_one_generation_per_call_with_metadata`, `::test_response_is_returned_unchanged`, `::test_inner_app_error_is_recorded_and_reraised`; live: `test_langfuse_live.py::test_generation_through_the_wrapper_with_a_real_model` | both |
| AC-5 | Backend failure never fails the run or changes the result | `test_otel_observer.py::test_failing_exporter_never_raises`, `test_langfuse_llm.py::test_failing_sink_never_changes_the_result` | fake |
| AC-6 | No forbidden keys, hashed ids, no text unless `LOG_PAYLOADS=true` | `test_adapters_privacy.py::test_no_forbidden_key_reaches_a_span_or_generation`, `::test_ids_are_pseudonymized`, `::test_text_only_with_log_payloads_true` | fake |
| AC-7 | Settings validation; secrets out of `repr`, logs and errors | `tests/test_config.py::test_observability_flags_default_off`, `::test_enabled_adapter_requires_its_settings`, `::test_observability_secrets_not_in_repr` | fake |
| AC-8 | Missing package with flag on gives `ConfigError` with hint | `test_adapters_factory.py::test_missing_package_raises_config_error_with_hint` | fake |
| AC-9 | Events from a real `ContextWorker` run with `FakeLLMClient` reach `OtelObserver` under one trace id; wrapped client is the one the Analyzer calls | `test_adapters_handoff.py::test_context_worker_run_reaches_otel_with_one_trace_id`, `::test_analyzer_calls_the_wrapped_client` | fake |
| AC-10 | `.env.example` and docs updated; `ruff` and `mypy --strict` pass; existing suites pass with default install | `api/tests/test_quality.py::test_ruff_and_mypy_pass`, `tests/foundation/test_repo_hygiene.py::test_env_example_has_required_variables`, `test_adapters_factory.py::test_env_example_lists_adapter_variables`, and the full `make test` | fake |

Supporting unit tests: `test_trace_context.py::test_pseudonym_is_stable_and_truncated`, `::test_contextvar_is_isolated_per_task`.

### Live check

Only AC-4 has a live check (optional; needs the owner's approval at run time).
- **File and function:** `api/tests/observability/test_langfuse_live.py::test_generation_through_the_wrapper_with_a_real_model`, marked `live`.
- **Model:** the cheapest model that supports structured output, the one used by RF-07's live check, via `LLM_MODEL`.
- **Input:** one short fictional message; at most 2 calls.
- **Cost cap:** US$ 0.01 in total and 2 model calls.
- **Assertions (never the exact text):** the wrapper returns a non-empty response; `input_tokens` and `output_tokens` are greater than zero; `cost_usd` is greater than zero and within the cap; `flush` returns without a sink error.
- **Evidence for the report:** the trace id and generation name to look up in the owner's Langfuse project, token counts, cost, model; no key, no text.
- **Needs:** `OPENROUTER_API_KEY`, `LLM_MODEL`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` and `LIVE_APPROVED=1` in the process environment. The test never reads `.env.local` and never prints a key. The plan does not run it.
- **OTel:** Live check not applicable: the mapping is fully proven with the in-memory exporter and no paid provider is involved.

### Verification script

Verification script: not applicable: no criterion depends on the DOM.

### Hand-off tests

No Section 9 cross-feature criterion exists for RF-10. The hand-off that matters is internal: RF-10 consumes RF-05 events and the RF-07 LLM call, proven by AC-9 with a real `ContextWorker` and `FakeLLMClient` (no mock of the event contract). Covered by the hand-off test of RF-09, implemented before this feature merges: RF-09 must call the two factories and `set_trace_context`; RF-09's own tests own that wiring.

### Test data and fixtures

`FakeLLMClient` and the recorded analyzer fixtures of `api/tests/context/` (RF-07); `InMemorySpanExporter` from the OTel SDK; fake `GenerationSink` and a failing sink defined in the test module. No database and no network for non-live tests.

### Not tested here

A real OTLP collector (the in-memory exporter proves the mapping; the OTLP wire format belongs to the SDK); Langfuse UI rendering; load or throughput; RF-09's wiring (RF-09's tests).
