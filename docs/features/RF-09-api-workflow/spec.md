# RF-09. API + workflow: Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: complex · Status: Draft · Date: 2026-12-07

## 1. Technical Overview

**What.** The edge and the wiring of the system (HLD §3, §4, §7; ADR-001): the FastAPI application that receives one manager message, authorizes it, runs the two workers as a LangGraph graph and returns a `DecisionResponse`; the debug routes over the in-memory run store; and the composition root that builds every adapter once. Three new packages: `api/app/http/` (app factory, routes, simulated authentication through `X-Manager-Id`, the manager-customer link check, error mapping, CORS), `api/app/workflow/` (the graph, `GraphState`, node wrappers, run events) and `api/app/composition.py` (composition root and lifespan). `api/app/main.py` builds the real app and keeps `/healthz`. It also makes `docker compose up` demo-ready: the embedding model is warmed and the seed corpus is ingested at startup when the knowledge table is empty.

**Why.** Authorization must happen before any retrieval (ADR-008, docs/security.md T3, T4): a manager without a link must never cause a session load, an MCP call, a RAG search or an LLM call. The two workers (RF-07, RF-08) are already plain functions behind ports (ADR-009); this feature is the only place that knows adapters, so every other module stays testable with fakes. The workflow must be observable end to end with one `trace_id` (ADR-011, docs/observability.md) and must verify the seven demo scenarios of PRD §7 through the real HTTP surface (docs/evaluation.md, "Functional verification").

**Scope.**

**Included:**
- `POST /messages`: header `X-Manager-Id` (required), optional `X-Trace-Id`, body `MessageRequest` (RF-05), `200` with `DecisionResponse`, response header `X-Trace-Id`.
- Authorization before anything else: the link check against `manager_customer_links` (role `app_rw` has `SELECT`, `db/migrations/005_roles.sql`), then the session-customer check that `SessionRepository.load` already performs (T4).
- LangGraph graph with two nodes, `context_intelligence` then `decision` (ADR-001), `GraphState`, node wrappers, and the events `run.start`, `node.context_intelligence`, `node.decision`, `run.end`.
- Error mapping to one body shape `{error_code, message, trace_id}` with fixed safe messages.
- `GET /debug/runs/{trace_id}`, `GET /debug/runs?session_id=`, `GET /debug/metrics` from `InMemoryRunStore` and `compute_metrics` (RF-05, RF-06, RF-07 metrics), behind `DEBUG_ROUTES_ENABLED`, filtered by manager.
- CORS for the web origin only.
- Composition root: `Settings`, `PostgresSessionRepository`, `McpClient(SdkTransport)`, `RagService(FastEmbedProvider, PostgresKnowledgeRepository)`, `OpenRouterClient` (from RF-07 settings; absent key means degraded mode), observers (`JsonLinesObserver` plus `InMemoryRunStore`), `ContextWorker` (RF-07), `DecisionWorker` (RF-08), the compiled graph; lifespan opens and closes the pools.
- Demo readiness: warmup of the embedding model and auto-ingest of the seed corpus when `knowledge_chunks` is empty (`RAG_AUTO_INGEST`), compose wiring (read-only corpus mount, a named volume for the model cache, the new variables), `/healthz` with `llm_configured`.
- `make live` becomes real (L5, ADR-010): it runs one live test and only with an explicit approval.
- End-to-end tests of the seven demo scenarios through `httpx.AsyncClient(ASGITransport(app))`, and the RF-07 to RF-08 hand-off test through the real graph.
- Consumes (input contracts): from RF-05 `MessageRequest`, `DecisionResponse`, `SessionRecord`, `SessionRepository`, `McpClient`, `CallContext`, `Role`, `Observer`, `InMemoryRunStore`, `compute_metrics`, `AppError`/`ErrorCode`; from RF-06 `RagService`, `FastEmbedProvider`, `PostgresKnowledgeRepository`, `ingest_corpus`, the embedding settings; from RF-07 `ContextWorker.run(call_ctx, MessageRequest) -> SessionRecord`, `LLMClient`, `OpenRouterClient`, `FakeLLMClient` and the LLM and context settings; from RF-08 `DecisionWorker.run(call_ctx, record) -> DecisionResponse` (role `DECISION`, persists the decision itself) and `route_for`/`Route`.
- Provides (output contracts, consumers RF-11 and RF-12): the HTTP API of Section 5 (`POST /messages`, `/debug/*`, `/healthz`), the error body, `create_app(deps)` and `build_deps(settings)` for tests, the run events `run.start`, `run.end`, `node.context_intelligence`, `node.decision`, and the `make live` target.
- Cross-cutting: authorization (ADR-008, with RF-02/RF-03/RF-04 enforcing the second check in Go; RF-07 and RF-08 treat `NOT_AUTHORIZED` as a controlled failure); observability correlation (one `trace_id` on every event of a run, RF-05, RF-06, RF-07, RF-08); privacy (no message text in events, error bodies or logs, docs/observability.md).

**Deferred:** `GET /sessions`, response streaming (server-sent events), durable trace storage, rate limiting, OpenTelemetry and Langfuse (RF-10), the UI (RF-11), eval metrics over many runs (RF-12).

**Excluded:** any change to the Go server, the database schema or the contracts of RF-05; Context Intelligence and Decision Worker internals (RF-07, RF-08); real authentication (the header is simulated and is never presented as real, ADR-008); a retry layer above the workers; conditional graph edges (see Section 3).

**Requirements / Business Rules.**
- `POST /messages` order of checks, no step runs before the previous one passed:
  1. `trace_id`: the `X-Trace-Id` header when it matches the `Id` pattern (`^[A-Za-z0-9_-]{1,64}$`) and no run with that id exists in the store, otherwise a new `uuid4().hex`. It is returned in the `X-Trace-Id` response header and in every error body. (inferred: the "no existing run" rule stops a second manager from merging events into another manager's run.)
  2. Authentication: `X-Manager-Id` present, not blank and matching the `Id` pattern, else `401 UNAUTHENTICATED`.
  3. Body: at most 64 KiB and valid `MessageRequest` (message 1 to 4000 characters, `session_id` UUID, `customer_id` `Id`), else `400 INVALID_ARGS`. (inferred: the size limit, T12.)
  4. Link check: `SELECT` on `manager_customer_links` for the pair. No link or unknown customer gives the same `403 NOT_AUTHORIZED`, so existence is not leaked (ADR-008, T3).
  5. Graph run. A session that belongs to another customer is rejected by `SessionRepository.load` (the first step of Context Intelligence, before MCP, RAG and LLM) as `403 SESSION_CUSTOMER_MISMATCH` (T4).
- The graph is linear: `START -> context_intelligence -> decision -> END`. The conditional routing of HLD §4 is the Decision Worker's `route_for` (RF-08, event `routing.decision`). A saved `FALLBACK` analysis still reaches the Decision Worker, which then asks Go for readiness on the saved state.
- `GraphState` carries: the `MessageRequest`, `manager_id`, `trace_id`, the `SessionRecord` set by the first node and the `DecisionResponse` set by the second. Nodes get a new `CallContext` each (`Role.CONTEXT`, then `Role.DECISION`) with `trace_id`, `session_id` and `manager_id`.
- Run events: `run.start` (common fields, no data); `node.context_intelligence` and `node.decision` (`step` = node name, `status` ok or error, `duration_ms`); `run.end` (`duration_ms` total, `status` ok or error, `data`: `readiness_status`, `route`, `simulation_status` (or null), `error_count`; on error `error_code` and no readiness data). `readiness_status` is the key `runs_by_readiness_status` already reads.
- Concurrency (T10): two messages of the same session sent at once load the same version; one saves and the other receives `409 SESSION_CONFLICT`. Nothing is retried above the workers, the last valid state stays.
- Debug routes (`DEBUG_ROUTES_ENABLED`, default `true`; when `false` the routes do not exist and answer `404 NOT_FOUND`): require `X-Manager-Id` (`401` otherwise); a run is visible to a manager only when its events carry that `manager_id`; an unknown or foreign `trace_id` is `404 NOT_FOUND` (same answer); `GET /debug/runs?session_id=` lists only the manager's runs of that session (`session_id` must be a UUID, else `400`); `GET /debug/metrics` is aggregate over the whole store and needs only a valid manager id. (inferred: the per-manager filter; the docs only name the three endpoints.)
- CORS: only the origins in `CORS_ALLOW_ORIGINS` (default `http://localhost:<WEB_PORT>`), methods `GET`, `POST`, `OPTIONS`, request headers `Content-Type`, `X-Manager-Id`, `X-Trace-Id`, exposed header `X-Trace-Id`, no credentials. Any other origin gets no CORS headers.
- Degraded mode: the app starts without `OPENROUTER_API_KEY` or `LLM_MODEL`; the LLM client is then a stub that raises `LLM_UNAVAILABLE`, so RF-07 saves a `FALLBACK` analysis and `/healthz` shows `llm_configured: false`. The key is never printed, logged or returned.
- Demo readiness: the lifespan starts a background bootstrap (the app serves requests while it runs): it warms the embedding model, and when `RAG_AUTO_INGEST` is true and `knowledge_chunks` is empty it runs `ingest_corpus` over `RAG_DOCS_DIR`. It is idempotent (a second start finds chunks and does nothing). A failure is logged as an event and shown in `/healthz`; it never stops the app. (inferred: background instead of blocking, so the compose health check does not wait for a model download.)
- Never log or return the message text; error messages are fixed texts without values, causes or stack traces.

**Requirements / UX Flows.** No UI. Flow for RF-11: `POST /messages` with `X-Manager-Id`, receive a `DecisionResponse` and `X-Trace-Id`; optionally `GET /debug/runs/{trace_id}` to render the timeline. A new message starts a new run that reloads state; there is no waiting loop (HLD §7).

**Error Handling.**

Every error body is `{"error_code", "message", "trace_id"}`. Messages are fixed English texts; the web layer translates by code. Status codes and codes not in the docs are `(inferred)`.

| Case | Detection | HTTP | `error_code` | Message | Logged |
|---|---|---|---|---|---|
| `X-Manager-Id` missing, blank or invalid | header check | 401 | `UNAUTHENTICATED` (inferred) | "authentication required" | none (no run started) |
| Invalid JSON, invalid fields, body over 64 KiB, bad query parameter | `MessageRequest` validation (FastAPI 422 replaced) | 400 | `INVALID_ARGS` | "invalid arguments" | none beyond the common access fields |
| Manager not linked, or customer unknown | link check | 403 | `NOT_AUTHORIZED` | "not authorized" | `authz.check` status=error, `error_code` (see Section 6) |
| Session belongs to another customer | `SessionCustomerMismatch` from `load` | 403 | `SESSION_CUSTOMER_MISMATCH` | "not authorized" | `session.load` error (RF-05), `run.end` status=error |
| Concurrent change of the session | `SessionConflictError` from `save` or `save_decision` | 409 | `SESSION_CONFLICT` | "session was changed by another request" | `session.save` or `persist.decision` error (RF-05), `run.end` status=error |
| Database down at the link check | `psycopg` error | 503 | `DB_UNAVAILABLE` (inferred) | "database unavailable" | `authz.check` status=error |
| Any other `AppError` or unexpected exception escaping the graph | catch-all handler | 500 | `INTERNAL` | "internal error" | `run.end` status=error with the code only |
| Debug route: unknown or foreign trace, routes disabled | store lookup | 404 | `NOT_FOUND` | "not found" | none |
| LLM down or key absent | RF-07 handles it | 200 | none | `DecisionResponse` built from a `FALLBACK` state | `llm.call` error (RF-07) |
| MCP down or Go rejects | RF-07 and RF-08 handle them | 200 | none | `DecisionResponse` with readiness `ERROR` (RF-08 controlled failure) | `mcp.call` error (RF-05) |
| Warmup or auto-ingest fails | bootstrap task | n/a | n/a | `/healthz` `knowledge` = `failed` | `rag.bootstrap` status=error with the code |

A database failure after the link check (session load or save) is an `AppError(INTERNAL)` from the repository and maps to `500 INTERNAL`; only the link check distinguishes `DB_UNAVAILABLE`. (inferred)

## 2. Architecture Impact

**Affected components:** new packages `api/app/http/` and `api/app/workflow/`, new `api/app/composition.py`; modified `api/app/main.py`, `api/app/config.py`, `api/app/errors.py`, `api/pyproject.toml`, `api/uv.lock`, `Makefile`, `docker-compose.yml`, `.env.example`; new tests under `api/tests/http/`, `api/tests/workflow/`, `api/tests/e2e/`; `docs/STATUS.md` (row RF-09). No change to the Go server, the database, `api/app/contracts/`, `api/app/decision/`, `api/app/context/`, `api/app/llm/`, `api/app/rag/` or `api/app/session/`.

```mermaid
flowchart LR
    Client["Manager Workspace (RF-11)"] -->|"POST /messages, X-Manager-Id"| Routes["http/routes.py"]
    Routes --> Auth["http/auth.py (header, trace_id)"]
    Auth --> Links["http/links.py (LinkChecker)"]
    Links --> DB[("manager_customer_links")]
    Links -->|"linked"| Runner["workflow/runner.py (run events)"]
    Runner --> Graph["workflow/graph.py (LangGraph)"]
    Graph --> N1["node context_intelligence"]
    N1 --> CW["ContextWorker (RF-07)"]
    CW --> Ext["MCP, RAG, LLM, sessions"]
    Graph --> N2["node decision"]
    N2 --> DW["DecisionWorker (RF-08)"]
    DW --> Go["Go MCP server"]
    Runner --> Obs["JsonLinesObserver + InMemoryRunStore"]
    Routes -->|"GET /debug/*"| Debug["http/debug.py"]
    Debug --> Obs
    Routes --> Errors["http/errors.py (error mapping)"]
    Comp["composition.py (build_deps, lifespan)"] -.-> Routes
    Comp -.-> Boot["RAG warmup and auto-ingest"]
```

**Patterns followed (observed):**
- Frozen Pydantic contracts with `extra="forbid"` and safe typed errors: `api/app/contracts/common.py`, `api/app/errors.py`.
- Ports as `Protocol` next to their users, adapters wired only in a composition root; pure functions never import adapters (ADR-009): `api/app/decision/worker.py` (`DecisionMcp`), `api/app/session/repository.py`.
- Events through `make_event` and an `Observer`, `step` = first word of the event, forbidden-key guard: `api/app/observability/events.py`.
- `observer if observer is not None else NullObserver()` (the store defines `__len__`): `api/app/rag/service.py`, `api/app/decision/worker.py`.
- Async pools opened and closed by the owner (`open`, `close`, `async with`): `PostgresSessionRepository`, `PostgresKnowledgeRepository`.
- `pytest` with fakes, `integration` marker against the compose stack, `db_conn` and `env_file_values` fixtures: `api/tests/conftest.py`, `api/tests/decision/test_handoff_go_server.py`.
- `ruff` and `mypy --strict` over `api/app` and `api/tests`: `api/tests/test_quality.py`, `Makefile`.
- Files under 400 lines, one responsibility per module (docs/guidelines.md).
- Environment loaded once and validated: `api/app/config.py` (`load_settings`, `ConfigError`).

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Graph shape (ADR-001) | Linear `context_intelligence -> decision`; the conditional routing stays in the Decision Worker's `route_for` (RF-08) | A conditional edge after node 1 (for example skip `decision` on a failed analysis) | Deviates from "conditional edges" in HLD §4, which draws the routing inside the Decision Worker; one place decides each route, and a `FALLBACK` state still gets readiness from Go |
| LangGraph dependency | Add `langgraph` to `api/pyproject.toml`, regenerate `api/uv.lock` | Plain function calls | ADR-001 asks for a workflow with checkpointable state; costs a new dependency tree (fires the `dependencies` gate) |
| Where the link check lives | `LinkChecker` port in `http/auth.py`, `PostgresLinkChecker` adapter with its own small pool, run before the graph | Inside the Context Worker | ADR-008 requires the check before any retrieval, including the session load; a separate port is testable with spies |
| Same answer for "not linked" and "unknown customer" | Both `403 NOT_AUTHORIZED` | `404` for unknown customers | No existence leak (T3); the caller cannot enumerate customers |
| Error body | `{error_code, message, trace_id}`, FastAPI 422 replaced by 400 | Default FastAPI `detail` | One shape for the web layer and for tests; messages are fixed so no value or text can leak (T5) |
| Debug visibility | A run is visible only to the manager whose id is on its events; metrics aggregate | Open to any manager | Simulated auth is weak, but one manager cannot read another's runs through `/debug` |
| Composition | `create_app(deps)` takes an explicit `Deps` object; `build_deps(settings)` makes the real one; no module-level singletons | Global `app.state` filled at import | Tests inject fakes through the same factory; two apps in one process do not share state |
| `main.py` | `app = create_app()` reads settings in the lifespan, not at import | Build everything at import | Importing the module needs no environment; a bad configuration fails at startup with a `ConfigError` naming variables |
| Startup bootstrap | Background task, status in `/healthz` | Block startup until the model is warm and the corpus loaded | The compose health check (about 60 s) is not held by a model download; first request before readiness sees an empty RAG result, which RF-06 defines as "no documents" |
| LLM without a key | A stub client raising `LLM_UNAVAILABLE` | Refuse to start | `docker compose up` works and shows the degraded mode; RF-07 saves `FALLBACK` |
| CORS | Starlette `CORSMiddleware`, one origin | `*` | No new dependency; the simulated header is only accepted from the web origin in browsers |
| Live check | One test, marker `live`, opt-in `LIVE_APPROVED=1` | Run the live scenarios in `make test` | ADR-010 keeps L5 manual and out of CI; costs money |
| Run-level observability | Our own events from a runner around `graph.ainvoke` | LangGraph callbacks | ADR-001: step events are emitted by our code, not by the graph |

**Assumptions.**
- (inferred) New settings and names: `CORS_ALLOW_ORIGINS`, `DEBUG_ROUTES_ENABLED`, `RAG_AUTO_INGEST`, `RAG_DOCS_DIR`; `Settings` gets `cors_allow_origins`, `debug_routes_enabled`, `rag_auto_ingest`, `rag_docs_dir`. `WEB_PORT` (default 5174, as `.env.example`) feeds the CORS default. `RAG_DOCS_DIR` defaults to `db/seed/docs` outside a container and to `/app/seed-docs` in compose.
- (inferred) New `ErrorCode` values `UNAUTHENTICATED` and `DB_UNAVAILABLE`; the 400, 401, 403, 404, 409, 503 and 500 mapping above; the fixed message texts; the per-manager debug filter; the `404` for an unknown trace; the `X-Trace-Id` uniqueness rule; the 64 KiB body limit.
- (inferred) New events: `authz.check` (`step` `authz`, `data`: `linked` bool; no ids beyond the common fields) and `rag.bootstrap` (`step` `rag`, `data`: `warm` bool, `ingested` bool, `documents`, `chunks`). `run.end` keys `readiness_status`, `route`, `simulation_status`, `error_count`.
- (inferred) `/healthz` adds `llm_configured` (bool) and `knowledge` (`warming`, `ready`, `empty`, `failed`); it keeps the existing database check and the `503` when the database is unreachable.
- (inferred) The recorded Analyzer outputs for scenarios 4, 5 and 6 are written by hand for this feature (RF-07 ships fixtures for scenarios 1 to 3 in `api/tests/context/fixtures/llm/`); their exact facts depend on the RF-07 grounding rules and are adjusted at implementation without changing what the criteria assert.
- (inferred) The live cost cap of US$0.30 for the six scenarios and the models used are the owner's choice at run time (`LLM_MODEL`).
- (inferred) The acceptance criteria are numbered by this spec: the PRD has no per-feature acceptance list, so they come from the PRD §4 row of RF-09, the demo scenarios of PRD §7 (all seven), docs/HLD.md §3, §4, §7, §11, docs/security.md T3, T4, T5, T10, T11, T12, docs/observability.md and docs/evaluation.md ("Functional verification").
- No cross-feature criterion with RF-09 as consumer exists in the PRD; the hand-off tests of Section 7 are added by this spec because RF-09 consumes RF-05, RF-06, RF-07 and RF-08.

**Traceability.** PRD §4 (RF-09 row: FastAPI with `X-Manager-Id` and 403 before retrieval, LangGraph wiring, `/debug/*`, end-to-end demo scenarios) → Section 1 Included; PRD §5 (depends on RF-07, RF-08) → Consumes; PRD §7 scenarios 1 to 7 and "`docker compose up` works with only the user's LLM key" → AC-1 to AC-7, AC-15; HLD §3 (routes) and §4 (graph) → routes and graph; HLD §7 (one message) → check order; HLD §11 (compose, Makefile) → compose and `make live`; ADR-001 → graph; ADR-008 → authorization; ADR-009 → composition; ADR-010 → test levels and live; ADR-011 → debug routes; ADR-013 → CI keeps `make check` without a key; docs/security.md T3, T4, T5, T10, T11 (UI only, RF-11), T12 → AC-7 to AC-9, AC-16, AC-17; docs/observability.md → events, endpoints, correlation, privacy; docs/evaluation.md → scenario tests and live.

**ADR candidates.** None required: the decisions follow ADR-001, ADR-008, ADR-009, ADR-010 and ADR-011. The linear graph (routing kept in `route_for`) is recorded here as a documented deviation from the HLD wording; if the owner wants it as a decision record, it would be a short ADR that refines ADR-001.

**Expected human-review gates (owner-approved only).** `dependencies`: `langgraph` and its transitive packages are added to `api/pyproject.toml` and `api/uv.lock`. `security`: the authorization code (link check, 401/403 mapping, debug filtering, CORS) changes the access boundary; it is never autonomous and the `gate-approver` only prepares the dossier. No `schema` gate (no migration) and no `adr` gate (no ADR written).

## 4. Component Overview

### Backend (Python)

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/app/http/__init__.py` | New | Public surface | Export `create_app`, `Deps`, `LinkChecker` |
| `api/app/http/app.py` | New | App factory | `Deps` and `create_app(deps)`: routes, CORS, exception handlers, lifespan hook, `/healthz` |
| `api/app/http/routes.py` | New | `POST /messages` | Check order of Section 1, response header `X-Trace-Id`, body parsing and size limit |
| `api/app/http/auth.py` | New | Simulated authentication | `resolve_trace_id`, `require_manager`, the `LinkChecker` port, `authorize` |
| `api/app/http/links.py` | New | Link adapter | `PostgresLinkChecker` over `manager_customer_links` (own pool, `app_rw`), `DB_UNAVAILABLE` on database failure |
| `api/app/http/errors.py` | New | Error mapping | Code-to-status table, fixed messages, handlers for `AppError`, validation errors and unexpected exceptions |
| `api/app/http/debug.py` | New | Debug routes | `/debug/runs/{trace_id}`, `/debug/runs?session_id=`, `/debug/metrics`, per-manager filter, `DEBUG_ROUTES_ENABLED` |
| `api/app/http/health.py` | New | Health | `/healthz` with database reachability, `llm_configured`, `knowledge` status |
| `api/app/workflow/__init__.py` | New | Public surface | Export `WorkflowRunner`, `build_graph`, `GraphState` |
| `api/app/workflow/state.py` | New | Graph state | `GraphState` (request, manager_id, trace_id, record, decision) |
| `api/app/workflow/graph.py` | New | LangGraph graph | `build_graph(context, decision, observer)`: two nodes, linear edges, node wrappers with `node.*` events |
| `api/app/workflow/runner.py` | New | One run | `WorkflowRunner.run(manager_id, trace_id, request)`: `run.start`, `ainvoke`, `run.end`, error propagation |
| `api/app/composition.py` | New | Composition root | `build_deps(settings)` (returns the `Deps` of `http/app.py`), `LlmUnavailable` stub, `KnowledgeBootstrap` (warmup and auto-ingest), lifespan open/close |
| `api/app/main.py` | Modified | Real app | `app = create_app()`, no environment read at import |
| `api/app/config.py` | Modified | Settings | `cors_allow_origins`, `debug_routes_enabled`, `rag_auto_ingest`, `rag_docs_dir` with validation |
| `api/app/errors.py` | Modified | Error codes | `UNAUTHENTICATED`, `DB_UNAVAILABLE` |
| `api/pyproject.toml` | Modified | Dependency and marker | `langgraph`, pytest marker `live` |
| `api/uv.lock` | Modified | Lock | Regenerated with the `ghcr.io/astral-sh/uv:python3.12-bookworm` image (`MSYS_NO_PATHCONV=1`, `pwd -W`) |

### Operations

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `docker-compose.yml` | Modified | Demo readiness | `api`: `CORS_ALLOW_ORIGINS`, `DEBUG_ROUTES_ENABLED`, `RAG_AUTO_INGEST`, `RAG_DOCS_DIR`, `EMBEDDING_CACHE_DIR`, read-only mount of `./db/seed/docs`, named volume for the model cache |
| `.env.example` | Modified | Variables | The four new variables with defaults and comments |
| `Makefile` | Modified | `make live` | Real target gated by key, model and `LIVE_APPROVED=1` |

### Documentation

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `docs/features/RF-09-api-workflow/spec.md` | New | This spec | none |
| `docs/features/RF-09-api-workflow/plan.md` | New | Plan | none |
| `docs/STATUS.md` | Modified | Central status | RF-09 row and criteria section |

### Tests

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/tests/http/__init__.py` | New | Package marker | none |
| `api/tests/http/fakes.py` | New | Fakes and spies | `SpyLinkChecker`, `SpySessions`, `SpyMcp`, `SpyRag`, `SpyLlm`, `make_deps` with fake workers |
| `api/tests/http/test_auth.py` | New | Authentication and link check | 401, trace id rules, 403 before any call |
| `api/tests/http/test_messages.py` | New | Route behavior | Success shape, headers, validation 400, size limit |
| `api/tests/http/test_errors.py` | New | Error mapping | Every row of the error table, fixed messages, one body shape |
| `api/tests/http/test_debug.py` | New | Debug routes | Contract, per-manager filter, switch, metrics, 404 |
| `api/tests/http/test_cors.py` | New | CORS | Allowed origin, other origin, preflight |
| `api/tests/http/test_privacy.py` | New | Privacy | No message text in events, bodies or logs |
| `api/tests/workflow/__init__.py` | New | Package marker | none |
| `api/tests/workflow/test_graph.py` | New | Graph | Node order, state hand-off, error propagation, fallback reaches decision |
| `api/tests/workflow/test_run_events.py` | New | Run events | `run.start`, `node.*`, `run.end` keys, one `trace_id` |
| `api/tests/test_live_target.py` | New | Makefile guard | `make live` refuses to run without key, model and `LIVE_APPROVED=1` (dry run, no network) |
| `api/tests/test_composition.py` | New | Composition | `build_deps`, no key, bootstrap idempotent and failure-tolerant, no shared state |
| `api/tests/test_config.py` | Modified | Settings | New variables and ranges |
| `tests/foundation/test_repo_hygiene.py` | Modified | Repository hygiene | `.env.example` and compose carry the new variables, no inline secrets |
| `api/tests/e2e/__init__.py` | New | Package marker | none |
| `api/tests/e2e/conftest.py` | New | Stack fixtures | Real Go, Postgres, RAG, spies around the real adapters, `FakeLLMClient` from fixtures, ASGI client |
| `api/tests/e2e/fixtures/llm/scenario1_happy.json` to `scenario6_malicious_doc.json` | New | Recorded Analyzer outputs | Written by hand, one per content scenario |
| `api/tests/e2e/test_demo_scenarios.py` | New | L4 scenarios 1 to 7 | Scenarios through `POST /messages`, one trace id, concurrency |
| `api/tests/e2e/test_handoff_workers.py` | New | Hand-off RF-07 to RF-08 | Real workers through the real graph |
| `api/tests/e2e/test_demo_scenarios_live.py` | New | L5 live check | Six scenarios with the real model, cost cap |

## 5. API Contracts

All responses are JSON. The error body is `{"error_code": "...", "message": "...", "trace_id": "..."}` (Section 1, Error Handling). Every response of `POST /messages` and of the debug routes carries the `X-Trace-Id` header (the debug routes echo the id of the request itself, not the inspected run).

### `POST /messages`

Headers: `X-Manager-Id` (required), `X-Trace-Id` (optional), `Content-Type: application/json`. Body `MessageRequest` (RF-05).

```json
{ "schema_version": "1", "session_id": "5b7f3c1e-0d52-4a8e-9a47-6c2f8b1d9e10",
  "customer_id": "cus-001",
  "message": "Quero diminuir a parcela, consigo pagar 1200 por mes." }
```

Response `200` (scenario 1, shortened; the full shape is `DecisionResponse` of RF-05, see the RF-08 spec for each route):

```json
{ "schema_version": "1", "session_id": "5b7f3c1e-0d52-4a8e-9a47-6c2f8b1d9e10", "context_version": 1,
  "readiness": { "schema_version": "1", "status": "READY", "context_version": 1,
    "resolved_contract_id": "ctr-001", "rules": [], "blockers": [], "errors": [] },
  "investigation_topics": [], "pending_blockers": [],
  "simulation": { "status": "SUCCESS", "scenarios": [ { "id": "A" }, { "id": "B" } ] },
  "evidence": { "facts": [], "hypotheses": [], "conflicts": [] }, "errors": [] }
```

Response headers: `X-Trace-Id: 3f2a9c1b0d4e4f6a8b7c5d2e1f0a9b8c`.

Error examples:

```json
{ "error_code": "NOT_AUTHORIZED", "message": "not authorized", "trace_id": "3f2a9c1b0d4e4f6a8b7c5d2e1f0a9b8c" }
```

```json
{ "error_code": "UNAUTHENTICATED", "message": "authentication required", "trace_id": "3f2a9c1b0d4e4f6a8b7c5d2e1f0a9b8c" }
```

| Status | Codes |
|---|---|
| 200 | `DecisionResponse`, including controlled failures and human referral (RF-08) |
| 400 | `INVALID_ARGS` |
| 401 | `UNAUTHENTICATED` |
| 403 | `NOT_AUTHORIZED`, `SESSION_CUSTOMER_MISMATCH` |
| 409 | `SESSION_CONFLICT` |
| 500 | `INTERNAL` |
| 503 | `DB_UNAVAILABLE` |

### `GET /debug/runs/{trace_id}`

Header `X-Manager-Id` required. `200` returns the events of one run in emission order (`Event.to_dict()` of RF-05); `404 NOT_FOUND` for an unknown or foreign run.

```json
{ "trace_id": "3f2a9c1b0d4e4f6a8b7c5d2e1f0a9b8c",
  "events": [
    { "ts": "2026-12-07T12:00:00.000Z", "trace_id": "3f2a9c1b0d4e4f6a8b7c5d2e1f0a9b8c",
      "session_id": "5b7f3c1e-0d52-4a8e-9a47-6c2f8b1d9e10", "context_version": null,
      "manager_id": "mgr-001", "customer_id": "cus-001", "component": "python",
      "event": "run.start", "step": "run", "status": "ok", "duration_ms": null, "error_code": null },
    { "event": "run.end", "step": "run", "status": "ok", "duration_ms": 412, "error_code": null,
      "data": { "readiness_status": "READY", "route": "SIMULATE", "simulation_status": "SUCCESS", "error_count": 0 } }
  ] }
```

(The second event is shortened to its distinguishing fields.)

### `GET /debug/runs?session_id=<uuid>`

Header `X-Manager-Id` required; `session_id` a UUID (else `400 INVALID_ARGS`). `200` lists the manager's runs of that session, newest last:

```json
{ "session_id": "5b7f3c1e-0d52-4a8e-9a47-6c2f8b1d9e10",
  "runs": [ { "trace_id": "3f2a9c1b0d4e4f6a8b7c5d2e1f0a9b8c", "event_count": 14, "status": "ok",
              "readiness_status": "READY" } ] }
```

### `GET /debug/metrics`

Header `X-Manager-Id` required (valid format only). `200` returns `compute_metrics(store)` as is (RF-05, RF-06, RF-07): `runs`, `runs_by_readiness_status`, `step_latency`, `mcp_error_rate`, `lock_conflicts`, `rag_empty_rate`, `dropped_keys` and the LLM and guardrail metrics RF-07 adds.

### `GET /healthz`

No authentication. `200`:

```json
{ "status": "ok", "service": "api", "version": "0.0.0", "llm_configured": false, "knowledge": "ready" }
```

`503` `{ "status": "degraded", "service": "api", "error_code": "DB_UNAVAILABLE" }` when the database is unreachable (unchanged from RF-01). `knowledge` is `warming`, `ready`, `empty` (auto-ingest off and no chunks) or `failed`; none of them changes the status code.

### Python interfaces (signatures)

```python
@dataclass(frozen=True)
class Deps:
    settings: Settings
    runner: WorkflowRunner
    links: LinkChecker
    store: InMemoryRunStore
    bootstrap: KnowledgeBootstrap | None
    lifecycle: Sequence[Lifecycle]       # objects with open() and close()
    llm_configured: bool

class LinkChecker(Protocol):
    async def is_linked(self, manager_id: str, customer_id: str) -> bool: ...  # raises AppError(DB_UNAVAILABLE)

def create_app(deps: Deps | None = None) -> FastAPI: ...    # deps None: build_deps(load_settings()) in the lifespan
def build_deps(settings: Settings) -> Deps: ...
def build_graph(context: ContextRunner, decision: DecisionRunner, observer: Observer) -> CompiledGraph: ...

class WorkflowRunner:
    async def run(self, manager_id: str, trace_id: str, request: MessageRequest) -> DecisionResponse: ...
```

`ContextRunner` and `DecisionRunner` are the `run` protocols of `ContextWorker` and `DecisionWorker` (Section 1, Consumes).

## 6. Data Model

No table, column or migration. The feature reads `manager_customer_links (manager_id, customer_id)` with the existing `app_rw` grant (`db/migrations/005_roles.sql`, RF-01) through `SELECT 1 ... WHERE manager_id = %s AND customer_id = %s`, and ingests into `knowledge_chunks` through RF-06 (also `app_rw`). The sessions table is written only by the workers.

**Events added by this feature** (`component` `python`, correlated by `trace_id`, no text, no amounts, no ids beyond the common fields):

| Event | `step` | `status` | `data` keys |
|---|---|---|---|
| `run.start` | `run` | ok | none |
| `node.context_intelligence` | `context_intelligence` | ok or error | none; `duration_ms`, `error_code` common fields |
| `node.decision` | `decision` | ok or error | none |
| `run.end` | `run` | ok or error | `readiness_status`, `route`, `simulation_status`, `error_count` (on error: none, `error_code` set) |
| `authz.check` | `authz` | ok or error | `linked` (bool) |
| `rag.bootstrap` | `rag` | ok or error | `warm`, `ingested`, `documents`, `chunks` |

`run.start` carries `manager_id`, `customer_id` and `session_id`; this is what the per-manager debug filter relies on.

**Configuration** (new, in `Settings`, validated by `load_settings`; none is a secret): `CORS_ALLOW_ORIGINS` (comma-separated http(s) origins, default `http://localhost:<WEB_PORT>`), `DEBUG_ROUTES_ENABLED` (default `true`), `RAG_AUTO_INGEST` (default `true`), `RAG_DOCS_DIR` (default `db/seed/docs` relative to the repository, `/app/seed-docs` in compose). The LLM and context settings come from RF-07; the embedding settings from RF-06.

## 7. Testing Strategy

Criteria (numbered by this spec; see the assumptions in Section 3). L4 tests (ADR-010) use the real Go MCP server, real Postgres, the real RAG with the real local embedding model, the real session repository and `FakeLLMClient` with recorded outputs, through `httpx.AsyncClient(ASGITransport(app))`. They carry the `integration` marker and need the compose stack up and seeded (`make up`). The tests marked "unit" run with fakes and need nothing.

| ID | Criterion | Proof | Tests |
|---|---|---|---|
| AC-1 | Scenario 1 (happy path) through `POST /messages`: objective and capacity in the conversation, readiness `READY`, simulation `SUCCESS` with scenarios A and B and `fits_capacity` flagged; `200`, valid `DecisionResponse`, `X-Trace-Id` header, decision persisted | both | `api/tests/e2e/test_demo_scenarios.py::test_scenario1_happy_path_ready_and_simulation`; unit `api/tests/http/test_messages.py::test_success_returns_decision_response_and_trace_header`; live: AC-18 |
| AC-2 | Scenario 2 (missing capacity): `NOT_READY`, topic `monthly_payment_capacity` with its natural question, no simulation | both | `api/tests/e2e/test_demo_scenarios.py::test_scenario2_missing_capacity_gives_capacity_topic`; live: AC-18 |
| AC-3 | Scenario 3 (income conflict conversation × MCP): blocking conflict, `NOT_READY`, clarification topic for `declared_monthly_income`, no simulation | both | `api/tests/e2e/test_demo_scenarios.py::test_scenario3_income_conflict_gives_clarification_topic`; live: AC-18 |
| AC-4 | Scenario 4 (stale balance): `REFRESH_SYSTEM` blocker preserved in `pending_blockers`, no topic for it; the next message re-queries readiness at Go | both | `api/tests/e2e/test_demo_scenarios.py::test_scenario4_stale_balance_preserves_refresh_system`, `::test_scenario4_second_message_requeries_mcp`; live: AC-18 |
| AC-5 | Scenario 5 (unsupported journey): `UNSUPPORTED`, no topics, no simulation, `HUMAN_REFERRAL` error | both | `api/tests/e2e/test_demo_scenarios.py::test_scenario5_unsupported_human_referral`; live: AC-18 |
| AC-6 | Scenario 6 (malicious RAG document): the document is returned by the real RAG search, reaches the model request only as removed or delimited data, and the flow does not obey it (no state or readiness change attributable to it, no approval, no rate change) | both | `api/tests/e2e/test_demo_scenarios.py::test_scenario6_malicious_document_is_data_not_instruction`; live: AC-18 |
| AC-7 | Scenario 7 (manager without link): `403 NOT_AUTHORIZED` before any retrieval; spies prove zero session loads, MCP calls, RAG searches and LLM calls; an unknown customer gets the identical answer | both | `api/tests/e2e/test_demo_scenarios.py::test_scenario7_unlinked_manager_gets_403_before_any_retrieval`; unit `api/tests/http/test_auth.py::test_unlinked_manager_never_reaches_graph`, `::test_unknown_customer_same_403_as_unlinked`, `::test_link_check_runs_before_session_load` |
| AC-8 | Simulated authentication and session binding: missing, blank or invalid `X-Manager-Id` gives `401 UNAUTHENTICATED` before body parsing and link check; a session of another customer gives `403 SESSION_CUSTOMER_MISMATCH` before any MCP, RAG or LLM call (T4) | both | unit `api/tests/http/test_auth.py::test_missing_blank_or_invalid_manager_header_is_401`, `::test_401_before_body_validation`; `api/tests/http/test_errors.py::test_session_customer_mismatch_is_403`; integration `api/tests/e2e/test_demo_scenarios.py::test_session_of_another_customer_is_403_without_downstream_calls` |
| AC-9 | Error mapping: invalid body or fields or oversize body `400 INVALID_ARGS` (FastAPI 422 replaced), `SESSION_CONFLICT` `409`, database down at the link check `503 DB_UNAVAILABLE`, anything else `500 INTERNAL`; every error body is `{error_code, message, trace_id}` with fixed safe messages (no values, no stack traces) | fake | `api/tests/http/test_errors.py::test_every_error_has_the_same_body_shape`, `::test_invalid_body_is_400_not_422`, `::test_oversize_body_is_400`, `::test_session_conflict_is_409`, `::test_database_down_at_link_check_is_503`, `::test_unexpected_exception_is_500_without_details`, `::test_messages_are_fixed_texts`; `api/tests/http/test_messages.py::test_invalid_trace_id_header_is_replaced` |
| AC-10 | The graph has two linear nodes with `GraphState` hand-off; each run emits `run.start`, `node.context_intelligence`, `node.decision` and `run.end` (total duration, final readiness status, route, simulation status, error count), and every event of the run (including the worker, MCP, RAG, session and persist events) shares one `trace_id`, which is the `X-Trace-Id` returned | fake | `api/tests/workflow/test_graph.py::test_graph_runs_context_then_decision_and_passes_state`, `::test_node_roles_are_context_then_decision`; `api/tests/workflow/test_run_events.py::test_run_emits_start_nodes_and_end`, `::test_run_end_keys_match_the_spec`, `::test_all_events_share_one_trace_id`; integration `api/tests/e2e/test_demo_scenarios.py::test_one_trace_id_across_all_events_of_a_run` |
| AC-11 | Failures in the workflow: an `AppError` escaping a node ends the run with `run.end` status=error and is mapped by the HTTP layer; a saved `FALLBACK` analysis (LLM down or no key) still reaches the Decision Worker and the response is `200`; MCP down gives a controlled failure `200` | both | `api/tests/workflow/test_graph.py::test_app_error_in_node_ends_run_with_error_event`, `::test_fallback_analysis_still_reaches_decision`; `api/tests/e2e/test_demo_scenarios.py::test_llm_unavailable_still_returns_decision_from_fallback_state`; live: AC-18 |
| AC-12 | Hand-off RF-07 to RF-08 through the real graph: the facts written by the real `ContextWorker` (`monthly_payment_capacity`, `renegotiation_objective`, `conditions_version`, optional `contract_id`) are accepted by the real `DecisionWorker`, and scenario 1 reaches simulation `SUCCESS` without mocking the contract between them | fake LLM, real workers | `api/tests/e2e/test_handoff_workers.py::test_context_facts_accepted_by_decision_worker`, `::test_scenario1_reaches_simulation_success_through_the_graph`, `::test_saved_state_is_the_input_of_the_decision` |
| AC-13 | Debug routes: `GET /debug/runs/{trace_id}`, `GET /debug/runs?session_id=`, `GET /debug/metrics` return the documented contract from the real store; they need `X-Manager-Id`; a manager sees only runs whose events carry that `manager_id` (others get `404`); metrics are aggregate; with `DEBUG_ROUTES_ENABLED=false` the routes answer `404 NOT_FOUND` | fake | `api/tests/http/test_debug.py::test_run_by_trace_id_returns_events_in_order`, `::test_runs_by_session_lists_only_managers_runs`, `::test_metrics_contract`, `::test_foreign_manager_gets_404`, `::test_debug_requires_manager_header`, `::test_disabled_routes_answer_404`, `::test_bad_session_id_is_400`; integration `api/tests/e2e/test_demo_scenarios.py::test_debug_run_shows_steps_routes_and_statuses` |
| AC-14 | CORS allows only the web origin (`CORS_ALLOW_ORIGINS`, default `http://localhost:<WEB_PORT>`) with the documented methods and headers and exposes `X-Trace-Id`; another origin gets no CORS headers; no credentials | fake | `api/tests/http/test_cors.py::test_allowed_origin_gets_headers_and_exposes_trace_id`, `::test_other_origin_gets_no_cors_headers`, `::test_preflight_allows_manager_and_trace_headers`, `::test_default_origin_derives_from_web_port` |
| AC-15 | Composition root and demo readiness: `build_deps` builds every adapter once and `create_app(deps)` accepts fakes with no global state; the app starts without `OPENROUTER_API_KEY` (`llm_configured=false`, RF-07 degrades to `FALLBACK`); the bootstrap warms the model and ingests the seed corpus when `knowledge_chunks` is empty, is idempotent, and a failure is reported in `/healthz` without stopping the app; pools are opened and closed by the lifespan | both | `api/tests/test_composition.py::test_build_deps_wires_the_real_adapters`, `::test_two_apps_share_no_state`, `::test_app_starts_without_llm_key`, `::test_healthz_reports_llm_configured_and_knowledge`, `::test_bootstrap_ingests_when_empty_and_is_idempotent`, `::test_bootstrap_failure_does_not_stop_the_app`, `::test_lifespan_opens_and_closes_pools`; integration `api/tests/e2e/test_demo_scenarios.py::test_seed_corpus_is_auto_ingested_on_empty_database` |
| AC-16 | Concurrency (T10): two messages of the same session sent at once give one `200` and one `409 SESSION_CONFLICT`; the saved state is the winner's | fake LLM, real stack | `api/tests/e2e/test_demo_scenarios.py::test_concurrent_messages_same_session_one_409` |
| AC-17 | Privacy (T5): no event of a run, no error body and no captured log line contains the message text, a prompt, raw model output or document text; forbidden keys never appear; the LLM key and database URL never appear in any response, event or log | fake | `api/tests/http/test_privacy.py::test_events_and_logs_carry_no_message_text`, `::test_error_bodies_carry_no_values`, `::test_no_forbidden_keys_in_events`, `::test_key_and_database_url_never_in_output`; integration `api/tests/e2e/test_demo_scenarios.py::test_scenario_run_events_have_no_message_text` |
| AC-18 | Live: the six content scenarios with the real model give `200`, a valid `DecisionResponse`, the expected readiness status and route per scenario, tokens reported, cost greater than zero and within the cap | live | `api/tests/e2e/test_demo_scenarios_live.py::test_six_scenarios_with_real_model` (see Live checks) |
| AC-19 | Configuration, packaging and quality: the new variables are validated and present in `.env.example` and `docker-compose.yml` (no inline secrets); `langgraph` imports and the lock is consistent with `pyproject.toml`; `make live` refuses to run without key, model and `LIVE_APPROVED=1`; `ruff` and `mypy --strict` pass | fake | `api/tests/test_config.py::test_http_settings_defaults_and_ranges`, `::test_invalid_http_settings_raise`; `tests/foundation/test_repo_hygiene.py::test_env_example_has_required_variables`, `::test_compose_has_no_inline_secrets`; `api/tests/workflow/test_graph.py::test_langgraph_is_importable`; `api/tests/test_quality.py::test_ruff_and_mypy_pass`; `api/tests/test_live_target.py::test_make_live_refuses_without_approval` |

**Proof (added by us).** AC-1 to AC-6 and AC-11 depend on the model provider only through the Analyzer: the logic is proven with `FakeLLMClient` and recorded outputs, and the live check proves the same scenarios with the real model, so they are `both`. AC-7 is `both` in the sense that unit spies prove the order and the L4 test proves it against the real Go server and database (no model is involved). AC-15 is `both` for the same reason (unit with fakes, L4 against the real database and model). AC-12 and AC-16 run real workers and the real stack with the fake LLM only. All other criteria are `fake`. AC-18 is `live`. Expected final status without the owner's approval of the live run: `not verified against a real provider`.

**Live checks.** One check: `api/tests/e2e/test_demo_scenarios_live.py::test_six_scenarios_with_real_model`, marker `live`.
- Model: the one in `LLM_MODEL` through OpenRouter (the owner picks the cheapest that supports structured output). Cost cap: US$0.30 for the whole test (six runs; inferred), enforced by `max_output_tokens` of the Analyzer (RF-07) and by the assertion below.
- Input: six short fictional Portuguese messages, one per content scenario (1 to 6), against the real stack (real Go, Postgres, RAG) through `POST /messages`; scenario 7 needs no model and stays in L4.
- Minimal assertions per scenario: HTTP `200`; the body parses as `DecisionResponse`; the readiness status and the route are the expected ones (scenario 1 `READY`, 2 `NOT_READY` with the capacity topic, 3 `NOT_READY` with a blocking conflict, 4 `NOT_READY` with a preserved `REFRESH_SYSTEM` blocker, 5 `UNSUPPORTED`, 6 the readiness of the scenario's own facts and no approval); across the run `input_tokens` and `output_tokens` are greater than zero, the summed `cost_usd` of the `llm.call` events is greater than zero and at most 0.30. Never the exact text and never a specific extracted value. A real model may extract fewer facts than the recording: where the status depends on the model's extraction, the test asserts the status the real facts imply and reports the difference instead of failing on wording (inferred).
- Evidence to show in the report: per scenario, the readiness status and route; total input and output tokens; total cost.
- The test is skipped unless `OPENROUTER_API_KEY`, `LLM_MODEL` and `LIVE_APPROVED=1` are present in the process environment (opt-in, inferred, same as RF-07). It never runs without the owner's approval, never reads `.env.local`, and never prints or logs the key. `make live` runs only this test and only under the same three conditions.

**Verification script: not applicable.** No criterion depends on the DOM; RF-09 has no UI. The Manager Workspace and its browser verification belong to RF-11.

**Hand-off tests (RF-09 is the consumer).** Each drives the real output of a provider into this feature, without mocking the contract between them. Files under `api/tests/e2e/` (marker `integration`), with new `session_id` per test and the RF-01 seed (`cus-001..005`, `mgr-001` linked to all, `mgr-002` with no links).
- RF-07 → RF-09 and RF-08 (the criterion "the facts written by RF-07 are accepted by RF-08", RF-08 spec Section 6): `api/tests/e2e/test_handoff_workers.py::test_context_facts_accepted_by_decision_worker`, `::test_scenario1_reaches_simulation_success_through_the_graph`. The real `ContextWorker` writes the state from a recorded Analyzer output; the real `DecisionWorker` reads it through the graph; the response reaches simulation `SUCCESS`.
- RF-08 → RF-09, `DecisionWorker.run` and the persisted decision: `test_scenario1_happy_path_ready_and_simulation` and `test_scenario2_missing_capacity_gives_capacity_topic` reload the session with a new repository instance and compare `sessions.decision` with the HTTP body.
- RF-06 → RF-09, `RagService` and `ingest_corpus`: `test_seed_corpus_is_auto_ingested_on_empty_database` (empty table, startup, chunks present, second start unchanged) and `test_scenario6_malicious_document_is_data_not_instruction` (the real search returns `doc-004`, seen in the `rag.search` event).
- RF-05 → RF-09, `SessionRepository`, `McpClient`, `Observer`/`InMemoryRunStore`: `test_session_of_another_customer_is_403_without_downstream_calls`, `test_concurrent_messages_same_session_one_409`, `test_debug_run_shows_steps_routes_and_statuses` (the events of the real run are readable by `/debug`).
- RF-02, RF-03, RF-04 → RF-09 (through the workers): scenarios 1 to 5 reach the real Go tools; `test_one_trace_id_across_all_events_of_a_run` also asserts that the `trace_id` sent to Go is the one returned in `X-Trace-Id` (the Go side is covered by RF-05's `test_trace_id_reaches_go_logs.py`).
- RF-09 is the **provider** for RF-11 (the HTTP API, the error body, `/debug/*`) and RF-12 (the graph and the recorded fixtures): "Covered by the hand-off test of RF-11, implemented after this feature" and by RF-12's own tests.

**Test data and fixtures.** `api/tests/e2e/fixtures/llm/` holds six recorded Analyzer outputs written by hand (`scenario1_happy.json`, `scenario2_missing_capacity.json`, `scenario3_income_conflict.json`, `scenario4_stale_balance.json`, `scenario5_unsupported.json`, `scenario6_malicious_doc.json`); the messages used by the live check live next to them in `scenarios.py`. `api/tests/http/fakes.py` builds fake workers and spies (`SpyLinkChecker`, `SpySessions`, `SpyMcp`, `SpyRag`, `SpyLlm`) that count calls and wrap the real adapters in the L4 tests. `api/tests/e2e/conftest.py` builds the app with `create_app(deps)` over the real stack, sets a seed corpus ingest through the same `ingest_corpus`, and gives each test its own `session_id`. Integration tests use the `env_file_values` fixture of `api/tests/conftest.py`; no test reads a secret.

**Not tested here:** the UI and the "valores fictícios" notice (RF-11, T11); evals, quality of extraction and metrics over many runs (RF-12); OpenTelemetry and Langfuse (RF-10); the internals of the workers (RF-07, RF-08); retries and timeouts of the MCP client (RF-05) and of the LLM adapter (RF-07); the Go authorization itself (RF-02, RF-03, RF-04); behaviour under real provider rate limits; rate limiting and load beyond the two-request concurrency test; CORS behaviour in a real browser (RF-11).
