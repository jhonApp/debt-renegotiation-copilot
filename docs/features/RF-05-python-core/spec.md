# RF-05. Python core: Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: complex · Status: Draft · Date: 2026-12-07

## 1. Technical Overview

**What.** The Python foundation of the agent, used by every later Python feature (RF-06 to RF-09): versioned Pydantic contracts; the `SessionRepository` that stores session state as JSONB with an optimistic lock; the single MCP client with a tool allowlist per worker; and the `Observer` with its in-memory run store and metrics. It contains no workflow, no LLM, no RAG and no HTTP routes except the existing `/healthz`.

**Why.** Boundaries must be validated once and trusted afterwards (docs/guidelines.md, Python): contracts guard HTTP, MCP and persisted state; the session must survive between runs and detect concurrent writes (ADR-003); the Go server must be reached through one audited, timeout-bounded client whose allowlist limits what each worker can call (ADR-002, ADR-008); and every later feature needs the same event vocabulary and `trace_id` correlation to be verifiable (ADR-011, docs/observability.md).

**Scope.**

**Included:**
- Pydantic v2 contracts, all frozen and carrying `schema_version: "1"`: `MessageRequest`, `DecisionResponse`, `ValidatedContextState`, `AnalysisOutput`, `InvestigationTopic`, and the request, response and error models of the three MCP tools that mirror the Go JSON (RF-02, RF-03, RF-04). Consistency rule: `DecisionResponse.simulation` is not null only if `readiness.status == "READY"`.
- `SessionRepository` over PostgreSQL (`sessions` table of RF-01): load with customer validation, save with optimistic lock on `context_version`, save decision.
- MCP client (official `mcp` SDK, Streamable HTTP): allowlist per worker role, Pydantic validation of arguments, injection of `trace_id`/`session_id`/`manager_id`, timeout, bounded retries on transport failures only, mapping of the Go error body to typed errors.
- `Observer` protocol, JSON Lines implementation, in-memory store of the last 200 runs, metric computation for `/debug/metrics`, content-key guard.
- Typed errors with stable `error_code`, environment configuration with validation.
- Tooling: `ruff` and `mypy --strict` in `make check`; `make test` also runs the new `api/tests/`.
- Consumes (input contracts): from RF-01 table `sessions` and role `app_rw`; from RF-02, RF-03 and RF-04 the MCP tool JSON (provider IDs below). Provides (output contracts, consumers RF-06 `Observer`; RF-07 contracts, repository, client and observer; RF-08 contracts, client, repository and observer; RF-09 observer store, repository and config): the Python modules of Section 4.
- Cross-cutting: authorization (ADR-008: the repository rejects a session of another customer, the client always sends `manager_id`) and observability correlation (ADR-011, §13.4).

**Excluded:** the LangGraph graph and routing (RF-09), Context Intelligence steps and `LLMClient` (RF-07), Decision Worker steps and the `TOPIC_CATALOG` (RF-08), RAG and embeddings (RF-06), FastAPI routes `/debug/*`, `X-Manager-Id` handling and the 403 (RF-09), OpenTelemetry and Langfuse adapters (RF-10), any Go change, any LLM call.

**Requirements / Business Rules.**
- Money is `int` cents and never `float`; ages are integer seconds. Money fields reject floats and bools.
- Every model is frozen. Models of the Go responses forbid unknown fields (`extra="forbid"`), so a contract drift fails a test instead of passing silently. Models of the LLM output forbid extra fields as well.
- `AnalysisOutput`: every fact and hypothesis carries `evidence_refs`; a value may be `null` when the text does not contain it; no financial value is accepted as official data (the Output Guardrails of RF-07 enforce the rest).
- `SessionRepository.load(session_id, customer_id, manager_id)`: no row returns an empty state at `context_version` 0 (not persisted); a row whose `customer_id` differs raises `SessionCustomerMismatch` (RF-09 answers 403). `save(...)` writes only when the stored version equals `expected_version`; success stores `expected_version + 1`; otherwise `SessionConflictError`, no retry, the last valid state stays (ADR-003). A new session is inserted at version 1 by a save with `expected_version == 0`; a concurrent insert of the same id is a conflict.
- `save_decision` writes `sessions.decision` only when the stored version equals the given version; the version does not change.
- MCP client: one client, three tools, two roles. `CONTEXT` may call `get_customer_context` only; `DECISION` may call `validate_decision_readiness` and `simulate_renegotiation` only. A call outside the role raises `TOOL_NOT_ALLOWED` before any network I/O. Timeout `MCP_TIMEOUT_S` (default 10); up to `MCP_MAX_RETRIES` (default 2) retries on connection errors and timeouts only; a domain error (`isError`) is never retried (guidelines rule 7; the tools are idempotent).
- Go error body `{error_code,message,trace_id}` becomes `AppError` with the same code (`NOT_AUTHORIZED`, `NOT_FOUND`, `INVALID_ARGS`, `STALE_CONTEXT`, `INTERNAL`); Python-only codes: `MCP_TIMEOUT`, `MCP_UNAVAILABLE`, `TOOL_NOT_ALLOWED`, `SESSION_CONFLICT`, `SESSION_CUSTOMER_MISMATCH`, `CONTRACT_VIOLATION` (response does not match the model).
- Observer: events carry the common fields of docs/observability.md (`ts, trace_id, session_id, context_version, manager_id, customer_id, component=python, event, step, status, duration_ms, error_code`); the keys `message`, `prompt`, `raw_output`, `document_text`, `content`, `payload`, `name` are dropped (same list as Go). The store keeps the last 200 runs by `trace_id`, queryable by `trace_id` and `session_id`.
- Metrics: runs by readiness status; p50 and p95 duration per step; MCP error rate by tool and code; optimistic-lock conflicts. (LLM token, guardrail and RAG metrics are added by RF-06 and RF-07 with their events.)
- Configuration is read from the environment only and validated at startup; secrets are never logged.

**Requirements / UX Flows.** No UI. Developer flow for later features: build a `CallContext` (trace, session, manager, role) → call the MCP client with a request model → receive a response model or an `AppError`; wrap each step with the `Observer`; load and save state through the repository.

**Error Handling.**

| Case | Detection | Response | Logged |
|---|---|---|---|
| Invalid contract input | Pydantic validation | `ValidationError` converted to `AppError(INVALID_ARGS)` at the boundary that receives it | event with `error_code`, no values |
| Tool outside the worker role | Allowlist check | `AppError(TOOL_NOT_ALLOWED)` before any I/O | `mcp.call` status=error |
| MCP timeout or connection failure | Client timeout, transport exception | Retry up to `MCP_MAX_RETRIES`, then `AppError(MCP_TIMEOUT)` or `AppError(MCP_UNAVAILABLE)` | `mcp.call` status=retry per retry, then error |
| Go domain error | `isError` result | `AppError` with the Go `error_code`, no retry | `mcp.call` status=error with the code |
| Response does not match the model | Pydantic validation of the tool result | `AppError(CONTRACT_VIOLATION)` | `mcp.call` status=error |
| Lock conflict | `UPDATE` affects 0 rows, or insert conflict | `SessionConflictError` (code `SESSION_CONFLICT`) | `session.save` status=error, conflict flag |
| Session of another customer | `customer_id` differs on load | `SessionCustomerMismatch` | `session.load` status=error |
| Database failure | psycopg exception, `DB_TIMEOUT_S` | `AppError(INTERNAL)`, no cause in the message | status=error |
| Forbidden key in an event | Observer guard | Key dropped, event still emitted | counter `observer.dropped_keys` |

## 2. Architecture Impact

**Affected components:** `api/app/` (new packages `contracts`, `session`, `mcp_client`, `observability`; new modules `config.py`, `errors.py`), `api/pyproject.toml` and `api/uv.lock` (modified), `Makefile` (modified), new tests under `api/tests/`.

```mermaid
flowchart LR
    Later["RF-07, RF-08, RF-09 (later features)"] --> Contracts["app.contracts (Pydantic, frozen)"]
    Later --> Repo["app.session.SessionRepository"]
    Later --> Client["app.mcp_client.McpClient"]
    Later --> Obs["app.observability.Observer"]
    Client --> Allow["ToolAllowlist (CONTEXT, DECISION)"]
    Client -->|"MCP Streamable HTTP /mcp"| Go["Go MCP server (RF-02, RF-03, RF-04)"]
    Client --> Contracts
    Repo --> Contracts
    Repo -->|"psycopg async, role app_rw"| DB[("PostgreSQL sessions")]
    Obs --> Out["stdout JSON Lines"]
    Obs --> Store["InMemoryRunStore (last 200 runs)"]
    Store --> Metrics["metrics()"]
    Repo --> Obs
    Client --> Obs
```

**Patterns followed.**
- Layer rule and ports as `Protocol`: docs/adr/ADR-009, docs/guidelines.md (Python).
- Pydantic at every boundary, typed errors with stable `error_code`, `match/case` on enums: docs/guidelines.md.
- Same event fields and forbidden keys as Go: `mcp-server/internal/obs/obs.go`.
- Go JSON shapes: `mcp-server/internal/customer/types.go`, `mcp-server/internal/readiness/types.go` (RF-03), `mcp-server/internal/simulation/types.go` (RF-04) and their golden files under `mcp-server/internal/mcptools/testdata/`.
- Table `sessions` and role `app_rw`: `db/migrations/003_sessions.sql`, `db/migrations/005_roles.sql`.
- Python project layout: `api/app/main.py` (FastAPI stub, `uv`, `pyproject.toml`) and `tests/foundation/` (pytest with the `.venv`).
- Config names already in `.env.example`: `DATABASE_URL`, `MCP_SERVER_URL`, `MCP_TIMEOUT_S`, `MCP_MAX_RETRIES`, `DB_TIMEOUT_S`, `LOG_PAYLOADS`.

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Concurrency model | Async: `psycopg` 3 async with pool, async MCP client, FastAPI and LangGraph `ainvoke` (owner) | Sync with `asyncio.run` wrappers | The official MCP client is async; one model end to end; tests need `pytest-asyncio` |
| DB access | `psycopg` 3 with raw parameterized SQL (inferred) | SQLAlchemy | Two queries, no ORM needed; less abstraction |
| MCP client | Official `mcp` Python SDK, Streamable HTTP (owner) | Hand-written JSON-RPC over `httpx` | Protocol handled by the SDK; one more dependency |
| Allowlist | By worker role: `CONTEXT` → `get_customer_context`; `DECISION` → readiness and simulation (owner) | One flat allowlist | Least privilege per worker; roles are an enum |
| Retries | Only transport failures and timeouts, never domain errors (owner) | Retry everything | Idempotent tools make retries safe; domain errors are deterministic |
| Contract strictness | `extra="forbid"` on Go response models and LLM output (inferred) | Ignore unknown fields | Drift between Go and Python fails a test at once; a Go field addition needs a Python change |
| Contract versioning | `schema_version: "1"` in every top-level contract plus committed JSON Schema snapshots (owner) | Free-form versions | Snapshot diff makes any contract change visible in review |
| Debug endpoints | RF-05 delivers the store and metrics; routes in RF-09 (owner) | Routes in RF-05 | Matches the PRD split; RF-05 has no HTTP surface |
| Observer content guard | Drop forbidden keys silently, count them (owner, parity with Go) | Raise an error | A bug never breaks a run; the counter exposes it |
| Test isolation for the repository | Unique UUID per test against the session database; no DELETE (the role has none) (inferred) | Truncate in teardown | Rows accumulate in the sandbox database only |

**Assumptions.**
- (inferred) Package and module names; the `CallContext` and `Role` types; the event field `data` for non-content extras.
- (inferred) `InvestigationTopic{code, title, description, question, blocker_refs[]}` is defined here because `DecisionResponse` needs it; RF-08 owns the catalog and its content.
- (inferred) `save_decision` keeps the version unchanged and requires it to match the stored version.
- (inferred) Python implementation starts after RF-03 and RF-04 are merged into `main`, so the golden fixtures and the hand-off tests of the three tools exist.
- (inferred) New runtime dependencies: `pydantic`, `psycopg[binary,pool]`, `mcp`, `httpx`; dev: `pytest-asyncio`, `ruff`, `mypy`. The `dependencies` gate escalates them to the owner. No Dockerfile or compose change is needed (nothing runs these modules until RF-09).
- (inferred) Integration tests run against the compose stack through the host ports in `.env.local` (`DATABASE_URL`, `MCP_SERVER_URL`) and fail, not skip, when the stack is down.
- (inferred) Acceptance criteria AC-1..AC-13 are derived from PRD §4 (RF-05), ADR-001/003/008/011, docs/observability.md, docs/guidelines.md and the original specification §9; docs/PRD.md has no numbered Section 9.
- Traceability: PRD §4 RF-05 → Sections 1, 4, 5; ADR-003 → repository; ADR-002/008 → client and allowlist; ADR-011 and docs/observability.md → observer, events, metrics, privacy; docs/guidelines.md → typing, frozen models, `ruff`/`mypy`; RF-02/03/04 specs → tool contracts.
- Candidate ADR: none; the choices follow existing ADRs.

## 4. Component Overview

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/app/config.py` | New | Configuration | `Settings` from env with validation and defaults |
| `api/app/errors.py` | New | Typed errors | `ErrorCode` enum, `AppError`, `SessionConflictError`, `SessionCustomerMismatch`, `ToolNotAllowed`, conversion helpers |
| `api/app/contracts/__init__.py` | New | Package exports | Re-export public models |
| `api/app/contracts/common.py` | New | Shared types | `Frozen` base, `Cents`, `SchemaVersion`, enums (`ReadinessStatus`, `BlockerType`, `Resolution`, `SimulationStatus`) |
| `api/app/contracts/mcp_tools.py` | New | Tool models | Request, response and error models of the three tools, mirroring the Go JSON |
| `api/app/contracts/state.py` | New | Session state | `ValidatedContextState`, `Fact`, `Hypothesis`, `Conflict`, `Gap`, `Sources`, empty-state factory |
| `api/app/contracts/analysis.py` | New | LLM output | `AnalysisOutput` with mandatory evidence refs |
| `api/app/contracts/decision.py` | New | HTTP contracts | `MessageRequest`, `DecisionResponse`, `InvestigationTopic`, consistency validator |
| `api/app/session/__init__.py` | New | Package exports | |
| `api/app/session/repository.py` | New | Persistence | `SessionRepository` port, `PostgresSessionRepository` (load, save with lock, save decision), `SessionRecord` |
| `api/app/mcp_client/__init__.py` | New | Package exports | |
| `api/app/mcp_client/allowlist.py` | New | Authorization of calls | `Role`, `ToolAllowlist` |
| `api/app/mcp_client/client.py` | New | MCP client | `McpClient`: validate, allowlist, inject ids, call with timeout and retries, map errors, emit `mcp.call` |
| `api/app/observability/__init__.py` | New | Package exports | |
| `api/app/observability/events.py` | New | Event model | `Event`, common fields, forbidden-key guard |
| `api/app/observability/observer.py` | New | Observer | `Observer` protocol, `JsonLinesObserver`, `CompositeObserver`, run helpers |
| `api/app/observability/store.py` | New | Run store | `InMemoryRunStore` (last 200 runs), queries by `trace_id` and `session_id` |
| `api/app/observability/metrics.py` | New | Metrics | Functions computing the minimum metrics from the store |
| `api/pyproject.toml`, `api/uv.lock` | Modified | Dependencies and tooling | Runtime and dev dependencies; `ruff` and `mypy --strict` configuration; pytest `asyncio_mode` and `integration` marker |
| `Makefile` | Modified | Targets | `test` runs `api/tests` and `tests`; `check` adds `ruff` and `mypy` |
| `api/tests/conftest.py` | New | Fixtures | Settings from `.env.local`, database pool, fake MCP server, fixed clock |
| `api/tests/contracts/test_contracts.py` | New | Contract tests | Validation, frozen, money, consistency, snapshots |
| `api/tests/contracts/snapshots/*.json` | New | Contract snapshots | JSON Schema of the top-level contracts |
| `api/tests/contracts/test_go_golden_fixtures.py` | New | Hand-off tests | Go golden JSON parsed by the Python tool models |
| `api/tests/session/test_session_repository.py` | New | Integration tests | Real Postgres, role `app_rw` |
| `api/tests/mcp_client/test_allowlist.py` | New | Unit tests | Roles and denial before I/O |
| `api/tests/mcp_client/test_client.py` | New | Unit tests | Ids, validation, retries, error mapping with a fake transport |
| `api/tests/mcp_client/test_client_against_go_server.py` | New | Hand-off tests | Real Go server over HTTP |
| `api/tests/mcp_client/test_trace_id_reaches_go_logs.py` | New | Cross-feature test | `trace_id` sent from Python appears in Go logs |
| `api/tests/observability/test_observer.py` | New | Unit tests | Events, common fields, forbidden keys |
| `api/tests/observability/test_store.py` | New | Unit tests | 200-run limit, queries, metrics |
| `api/tests/test_config.py` | New | Unit tests | Defaults and invalid values |
| `api/tests/test_quality.py` | New | Quality gate | `ruff` and `mypy --strict` pass |

## 5. API Contracts

No HTTP endpoint is added. The public contracts are the Pydantic models (JSON shape below) and the Python interfaces.

**`MessageRequest`** (input of RF-09):

```json
{ "schema_version": "1", "session_id": "5b1c6f6e-0c1e-4a3a-9a52-2f2b1a9a0001", "customer_id": "cus-001", "message": "Quero diminuir a parcela, consigo pagar 1200 por mes." }
```

`session_id` is a UUID, `customer_id` 1–64 `[A-Za-z0-9_-]`, `message` 1–4000 characters (inferred).

**`ValidatedContextState`** (persisted in `sessions.state`, produced by RF-07):

```json
{
  "schema_version": "1", "session_id": "5b1c6f6e-0c1e-4a3a-9a52-2f2b1a9a0001", "customer_id": "cus-001",
  "context_version": 3,
  "intent": { "type": "REDUCE_INSTALLMENT", "evidence_refs": ["msg-1"] },
  "facts": [ { "field": "monthly_payment_capacity", "value": 120000, "source": "conversation", "as_of": "2026-12-07T12:00:00Z", "ref": "msg-1", "confirmed": true } ],
  "hypotheses": [ { "statement": "Customer prefers a longer term", "evidence_refs": ["msg-1"] } ],
  "conflicts": [ { "field": "declared_monthly_income", "sources": ["conversation", "mcp"], "blocking": true } ],
  "gaps": [ { "field": "renegotiation_objective" } ],
  "sources": { "mcp_as_of": "2026-12-07T11:00:00Z", "rag_doc_ids": ["doc-004"] },
  "analysis_status": "OK"
}
```

`analysis_status` ∈ `OK | FALLBACK`. `Fact.value` is `str | int | bool | null`; money facts are integer cents.

**`AnalysisOutput`** (LLM structured output, validated by RF-07 guardrails):

```json
{
  "schema_version": "1",
  "intent": { "type": "REDUCE_INSTALLMENT", "evidence_refs": ["msg-1"] },
  "facts": [ { "field": "monthly_payment_capacity", "value": 120000, "evidence_refs": ["msg-1"] } ],
  "hypotheses": [ { "statement": "Customer prefers a longer term", "evidence_refs": ["msg-1"] } ],
  "conflicts": []
}
```

A fact or hypothesis with an empty `evidence_refs` is rejected; `value` may be `null`.

**`DecisionResponse`** (output of RF-09):

```json
{
  "schema_version": "1", "session_id": "5b1c6f6e-0c1e-4a3a-9a52-2f2b1a9a0001", "context_version": 4,
  "readiness": { "schema_version": "1", "status": "NOT_READY", "context_version": 4, "resolved_contract_id": "ctr-002", "rules": [], "blockers": [], "errors": [] },
  "investigation_topics": [ { "code": "monthly_payment_capacity", "title": "Capacidade mensal de pagamento", "description": "...", "question": "...", "blocker_refs": ["R5"] } ],
  "pending_blockers": [],
  "simulation": null,
  "evidence": { "facts": [], "hypotheses": [], "conflicts": [] },
  "errors": []
}
```

Rules: `simulation` is null unless `readiness.status == "READY"`; `readiness.context_version == context_version`; `simulation.context_version == context_version` when present.

**MCP tool models** mirror the Go responses exactly (field names, nullability and `extra="forbid"`): `CustomerContextResponse` (RF-02, spec Section 5), `ReadinessResult` and `ReadinessRequest` (RF-03, spec Section 5), `SimulationResult` and `SimulationRequest` (RF-04, spec Section 5), and `ToolErrorBody {error_code, message, trace_id}`.

**Python interfaces** (signatures only):

```python
class SessionRepository(Protocol):
    async def load(self, session_id: UUID, customer_id: str, manager_id: str) -> SessionRecord: ...
    async def save(self, record: SessionRecord, new_state: ValidatedContextState) -> SessionRecord: ...
    async def save_decision(self, session_id: UUID, context_version: int, decision: DecisionResponse) -> None: ...

class McpClient:
    async def get_customer_context(self, ctx: CallContext, req: CustomerContextRequest) -> CustomerContextResponse: ...
    async def validate_decision_readiness(self, ctx: CallContext, req: ReadinessRequest) -> ReadinessResult: ...
    async def simulate_renegotiation(self, ctx: CallContext, req: SimulationRequest) -> SimulationResult: ...

class Observer(Protocol):
    def emit(self, event: Event) -> None: ...
```

`CallContext(trace_id, session_id, manager_id, role)`; `SessionRecord(session_id, customer_id, manager_id, context_version, state, decision)`.

## 6. Data Model

No migration. RF-05 uses the RF-01 `sessions` table through the `app_rw` role:

| Operation | SQL shape | Notes |
|---|---|---|
| Load | `SELECT customer_id, manager_id, context_version, state, decision FROM sessions WHERE session_id = %s` | no row → empty state, version 0 |
| Insert (first save) | `INSERT INTO sessions (session_id, customer_id, manager_id, context_version, state) VALUES (%s, %s, %s, 1, %s) ON CONFLICT (session_id) DO NOTHING` | 0 rows → conflict |
| Update (lock) | `UPDATE sessions SET state = %s, context_version = context_version + 1, updated_at = now() WHERE session_id = %s AND context_version = %s AND customer_id = %s` | 0 rows → conflict |
| Save decision | `UPDATE sessions SET decision = %s, updated_at = now() WHERE session_id = %s AND context_version = %s` | 0 rows → conflict |

`state` and `decision` are JSONB written from `model_dump(mode="json")`. All SQL is parameterized. The role has no DELETE on `sessions` (RF-01), so repository tests use a fresh UUID each. The integration tests need the seed customer `cus-001` and manager `mgr-001` (foreign keys).

## 7. Testing Strategy

Acceptance criteria are derived (inferred); all are proven `fake` (fake transport, real Postgres or the real Go server; no LLM involved). Python tests run with the `.venv` pytest through `make test`; integration tests (marker `integration`) use the compose stack and the session database from `.env.local`. They fail, not skip, when the stack is down (the CI job `stack` runs them).

| # | Criterion | Tests | Proof |
|---|---|---|---|
| AC-1 | Contracts validate good input and reject bad input: frozen models, `schema_version`, integer money (floats and bools rejected), `message` limits, mandatory `evidence_refs`, and `DecisionResponse` rejects a simulation unless readiness is `READY` | `api/tests/contracts/test_contracts.py::test_message_request_limits`, `::test_models_are_frozen`, `::test_money_fields_reject_floats_and_bools`, `::test_analysis_output_requires_evidence_refs`, `::test_decision_response_simulation_requires_ready`, `::test_decision_response_versions_must_match`, `::test_contract_json_schema_snapshots` | fake |
| AC-2 | The Go golden JSON of the three tools parses into the Python tool models, and an unknown field is rejected (hand-off from RF-02, RF-03, RF-04) | `api/tests/contracts/test_go_golden_fixtures.py::test_customer_context_golden_parses`, `::test_readiness_goldens_parse`, `::test_simulation_golden_parses`, `::test_unknown_field_is_rejected` | fake |
| AC-3 | A new session loads as empty at version 0; the first save stores version 1; a save stores `version + 1` and the state round-trips; the decision is saved | `api/tests/session/test_session_repository.py::test_load_new_session_returns_empty_state_v0`, `::test_first_save_creates_version_1`, `::test_save_increments_version_and_roundtrips_state`, `::test_save_decision_persists` | fake |
| AC-4 | Optimistic lock: a stale `expected_version` raises `SessionConflictError` and the last valid state stays; of two concurrent saves from the same version exactly one wins | `test_session_repository.py::test_stale_version_conflict_keeps_last_valid_state`, `::test_concurrent_saves_one_wins_one_conflicts`, `::test_concurrent_first_insert_one_wins` | fake |
| AC-5 | A session of another customer is rejected on load | `test_session_repository.py::test_load_rejects_session_of_another_customer` | fake |
| AC-6 | The allowlist lets each role call only its tools and raises `TOOL_NOT_ALLOWED` before any network I/O | `api/tests/mcp_client/test_allowlist.py::test_context_role_allows_only_get_customer_context`, `::test_decision_role_allows_readiness_and_simulation`; `api/tests/mcp_client/test_client.py::test_disallowed_tool_raises_before_network` | fake |
| AC-7 | The client validates arguments before calling and injects `trace_id`, `session_id` and `manager_id` from the `CallContext` | `test_client.py::test_invalid_arguments_raise_invalid_args_before_call`, `::test_ids_are_injected_from_call_context` | fake |
| AC-8 | Timeouts and connection failures are retried up to `MCP_MAX_RETRIES` then become `MCP_TIMEOUT` or `MCP_UNAVAILABLE`; domain errors are not retried and keep the Go `error_code`; a malformed result is `CONTRACT_VIOLATION` | `test_client.py::test_timeout_retries_are_bounded`, `::test_connection_failure_retries_then_unavailable`, `::test_domain_error_is_not_retried`, `::test_error_body_maps_to_typed_app_error`, `::test_malformed_result_is_contract_violation` | fake |
| AC-9 | Against the real Go server: `get_customer_context` for cus-001 succeeds, an unlinked manager gets `NOT_AUTHORIZED`, readiness returns `READY` for the happy path, and the simulation returns the reference scenarios A and B (hand-off from RF-02, RF-03, RF-04) | `api/tests/mcp_client/test_client_against_go_server.py::test_get_customer_context_cus001_success`, `::test_unlinked_manager_is_not_authorized`, `::test_readiness_cus001_is_ready`, `::test_simulation_reference_case` | fake |
| AC-10 | One run emits events that share the same `trace_id` and carry the common fields; stdout lines are valid JSON; forbidden content keys are dropped and counted | `api/tests/observability/test_observer.py::test_run_events_share_trace_id_and_common_fields`, `::test_jsonl_lines_are_valid_json`, `::test_forbidden_content_keys_are_dropped` | fake |
| AC-11 | The store keeps only the last 200 runs, answers queries by `trace_id` and `session_id`, and the metrics (runs by readiness status, p50 and p95 per step, MCP error rate by tool and code, lock conflicts) are computed from it | `api/tests/observability/test_store.py::test_store_keeps_last_200_runs`, `::test_query_by_trace_id_and_session_id`, `::test_metrics_runs_by_readiness_status`, `::test_metrics_step_percentiles`, `::test_metrics_mcp_error_rate`, `::test_metrics_lock_conflicts` | fake |
| AC-12 | The `trace_id` sent by the Python client appears in the Go server logs (the Python side of the check left by RF-02) | `api/tests/mcp_client/test_trace_id_reaches_go_logs.py::test_trace_id_appears_in_go_logs` | fake |
| AC-13 | Configuration validates the environment, and `ruff` and `mypy --strict` pass on `api/app` | `api/tests/test_config.py::test_load_defaults`, `::test_invalid_values_raise`; `api/tests/test_quality.py::test_ruff_and_mypy_pass` | fake |

**Live check:** not applicable. No criterion depends on a model provider or an agent.

**Verification script:** not applicable. No criterion depends on the DOM.

**Hand-off tests.** RF-05 consumes the MCP tool JSON of RF-02, RF-03 and RF-04, so it owns the hand-off tests that prove the data reaches the consumer: AC-2 (Go golden fixtures parsed by the Python models) and AC-9 (real server called by the Python client for all three tools). AC-12 proves the correlation id crosses the boundary. RF-05 is the provider of the contracts, repository, client and observer: the consumers' hand-off tests belong to RF-07, RF-08 and RF-09, implemented after this feature.

**Test data and fixtures.** The Go golden files under `mcp-server/internal/mcptools/testdata/` (RF-02, RF-03, RF-04); a fake MCP transport for the client unit tests; the RF-01 seed (`cus-001`, `mgr-001`, `mgr-002`); a fixed clock for the observer; the session database from `.env.local`.

**Not tested here:** the LangGraph workflow (RF-09), Context Intelligence and Decision Worker steps (RF-07, RF-08), the `/debug/*` routes (RF-09), the OpenTelemetry and Langfuse adapters (RF-10), behaviour under concurrent load beyond the two-writer lock test.
