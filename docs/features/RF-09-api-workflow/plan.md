# RF-09. API + workflow: Implementation Plan

Spec: docs/features/RF-09-api-workflow/spec.md · Complexity: complex · Phases: 4

## Prerequisites

- Features implemented on `main` (STATUS `success`): RF-01 (schema, seed, compose), RF-02, RF-03, RF-04 (Go tools), RF-05 (contracts, `SessionRepository`, `McpClient`, `Observer`, `InMemoryRunStore`), RF-06 (`RagService`, `FastEmbedProvider`, `ingest_corpus`), RF-08 (`DecisionWorker`, `route_for`).
- **RF-07 (Context Intelligence Worker) must be merged on `main` before this branch is implemented.** RF-09 consumes `ContextWorker.run(call_ctx, MessageRequest) -> SessionRecord`, `LLMClient`, `OpenRouterClient`, `FakeLLMClient` and the LLM and context settings from RF-07 (`api/app/context/`, `api/app/llm/`, `api/app/config.py`). Until then it exists only in the worktree `../agente-itau-rf07`; this plan assumes its public names as written in its spec. Rebase `feat/RF-09-api-workflow` on `main` after RF-07 is merged and re-read its code before step 4.
- Work in the worktree `../agente-itau-rf09` on branch `feat/RF-09-api-workflow`; a copied `.env.local` with its own dev port (default plus one where the default is taken) and its own database name (`<project>_claude_rf09_...`) if migrations are needed; never touch another session's database, port or `.env.local`. The compose stack (`postgres`, `mcp-server`) must be up and seeded for the integration tests; run the heavy checks (`make test`, Go suite) in series.
- Expected human-review gates, owner-approved only: `dependencies` (`langgraph` and `api/uv.lock`, step 1) and `security` (authorization, error mapping, debug filtering and CORS, steps 7 to 12). No migration and no ADR, so no `schema` or `adr` gate. The `gate-approver` prepares the `security` dossier; the owner approves it by hand.
- The lock is regenerated with the docker uv image `ghcr.io/astral-sh/uv:python3.12-bookworm` (`MSYS_NO_PATHCONV=1`, `pwd -W` on Windows), as in earlier features.
- New settings: `CORS_ALLOW_ORIGINS`, `DEBUG_ROUTES_ENABLED`, `RAG_AUTO_INGEST`, `RAG_DOCS_DIR` (spec Section 6). No other new variable, and no migration.
- Commits: one per phase, English messages in the style of the last commits (`feat(RF-09): phase N ...`), no force-push; the PR is opened only after `verify-feature` sets `success`.
- Live check: `api/tests/e2e/test_demo_scenarios_live.py::test_six_scenarios_with_real_model`, needs `OPENROUTER_API_KEY`, `LLM_MODEL` and `LIVE_APPROVED=1` in the process environment, cost cap US$0.30. It never runs without the owner's approval; the plan and the implementing session never read or print the key.

## Phase 1: Dependency, settings, errors and the workflow

**Goal:** the graph runs the two real worker interfaces in order with a `GraphState`, emits the run events with one `trace_id`, and the settings and error codes of the feature exist, all with fakes and no HTTP.

**Covers:** RF-09 graph and run events; AC-10, AC-11 (graph part), AC-19 (settings, dependency).

**Steps:**

1. **Dependency** - Add `langgraph` to the API dependencies and regenerate the lock with the docker uv image; this fires the `dependencies` gate (spec Section 3).
2. **Settings** - Add and validate the four new variables in `Settings` and `load_settings`, following the existing `_boolean`, `_integer` style, with the CORS default derived from `WEB_PORT` (spec Section 6).
3. **Error codes** - Add `UNAUTHENTICATED` and `DB_UNAVAILABLE` to `ErrorCode` without changing any existing code (spec Section 3).
4. **GraphState and graph** - Define `GraphState` and build the linear LangGraph graph with the two node wrappers, each with its own `CallContext` role, so a worker error propagates and the saved record flows to the decision node (spec Section 1, Requirements).
5. **WorkflowRunner and run events** - Wrap the compiled graph to emit `run.start`, `node.context_intelligence`, `node.decision` and `run.end` with the keys of spec Section 6, and re-raise errors after `run.end` status=error.
6. **Workflow test support** - Add the fakes and spies (workers, repository, MCP, RAG, LLM, link checker) that Phases 2 to 4 reuse (spec Section 7, Test data and fixtures).

**Done when:** `api/tests/workflow/test_graph.py` and `api/tests/workflow/test_run_events.py` pass (spec Section 7: AC-10, AC-11 graph tests including `test_langgraph_is_importable`), `api/tests/test_config.py::test_http_settings_defaults_and_ranges` and `::test_invalid_http_settings_raise` pass; `ruff` and `mypy --strict` are clean.

## Phase 2: HTTP layer

**Goal:** the FastAPI application answers `POST /messages`, the debug routes, `/healthz` and CORS with fakes injected through `create_app(deps)`, with authorization before any retrieval and one error body.

**Covers:** RF-09 FastAPI, authorization, debug routes; AC-1 (route shape), AC-7 (unit), AC-8, AC-9, AC-13, AC-14, AC-17 (unit).

**Steps:**

7. **Authentication and trace id** - Resolve `X-Trace-Id` (accepted only when it matches the pattern and no run uses it) and require a valid `X-Manager-Id`, answering 401 before the body is read (spec Section 1, check order).
8. **Link checker** - Define the `LinkChecker` port and its Postgres adapter over `manager_customer_links`, mapping database failures to `DB_UNAVAILABLE` and emitting `authz.check`; not linked and unknown customer give the same answer (spec Sections 5 and 6).
9. **Error mapping** - Map every `AppError`, validation error and unexpected exception to the status table and the fixed-message body `{error_code, message, trace_id}`, replacing FastAPI's 422 (spec Section 1, Error Handling).
10. **`POST /messages` route and app factory** - Implement `Deps`, `create_app(deps)` and the route in the documented order (trace id, manager, body, link check, graph run), returning the `DecisionResponse` and the `X-Trace-Id` header.
11. **Debug routes** - Expose `/debug/runs/{trace_id}`, `/debug/runs?session_id=` and `/debug/metrics` over the run store, filtered by the manager's events, behind the `DEBUG_ROUTES_ENABLED` switch (spec Section 5).
12. **CORS and health** - Add the single-origin CORS middleware and extend `/healthz` with `llm_configured` and `knowledge`, keeping the database check (spec Section 5).

**Done when:** `api/tests/http/test_auth.py`, `test_messages.py`, `test_errors.py`, `test_debug.py`, `test_cors.py` and `test_privacy.py` pass (spec Section 7: AC-7 unit tests, AC-8, AC-9, AC-13, AC-14, AC-17 unit tests); `ruff` and `mypy --strict` are clean; the security dossier inputs (the tests above) are ready for the `gate-approver`.

## Phase 3: Composition root and demo readiness

**Goal:** the real app builds from the environment, starts without an LLM key, loads the seed corpus when needed, and `docker compose up` plus `make live` are wired.

**Covers:** RF-09 composition, demo readiness (PRD §7 "`docker compose up` with only the user's LLM key"); AC-15, AC-19.

**Steps:**

13. **Composition root** - Build every adapter once into `Deps` (sessions, MCP client, RAG with the local embedding provider, LLM client or the unavailable stub, observers, both workers, the graph, the link checker), with no module-level state (spec Section 3).
14. **Knowledge bootstrap and lifespan** - Run the warmup and the idempotent auto-ingest in the background, report the outcome in `/healthz` and the `rag.bootstrap` event, never stop the app on failure, and open and close every pool in the lifespan.
15. **`main.py`** - Replace the foundation stub with `app = create_app()` that reads the environment only in the lifespan.
16. **Compose and environment** - Add the new variables to `.env.example` and `docker-compose.yml`, mount the seed corpus read-only into the `api` service and add a named volume for the model cache, without inline secrets.
17. **`make live`** - Replace the placeholder with a target that runs only the live test and refuses without key, model and `LIVE_APPROVED=1`.

**Done when:** `api/tests/test_composition.py`, `api/tests/test_live_target.py::test_make_live_refuses_without_approval`, `api/tests/test_config.py` and `tests/foundation/test_repo_hygiene.py` pass (spec Section 7: AC-15 unit tests, AC-19); `docker compose up` (`make up`) brings `api` healthy and `/healthz` reports `knowledge`; `ruff` and `mypy --strict` are clean.

## Phase 4: End to end, hand-off and live check

**Goal:** the seven demo scenarios and the cross-feature hand-off are proven through `POST /messages` against the real stack, and the live check exists, skipped without approval.

**Covers:** RF-09 end-to-end demo scenarios; AC-1 to AC-8, AC-10 to AC-13, AC-15 to AC-18 (integration and live parts); the hand-off tests RF-07 to RF-08, RF-08, RF-06 and RF-05 to RF-09.

**Steps:**

18. **E2E fixtures and conftest** - Write the six recorded Analyzer outputs by hand and the fixtures that build the app over the real stack with spies around the real adapters (spec Section 7, Test data and fixtures).
19. **Scenario tests** - Prove scenarios 1 to 7 through the ASGI client, plus the one-trace-id, debug, privacy, concurrency, fallback and auto-ingest checks listed in spec Section 7.
20. **Hand-off tests** - Drive the real `ContextWorker` output into the real `DecisionWorker` through the real graph and reload the saved session and decision with a new repository instance (spec Section 7, Hand-off tests).
21. **Live check** - Write the opt-in live test for the six content scenarios with the cost cap and the minimal assertions of spec Section 7; it is skipped without the three environment conditions and is never run by the implementing session.
22. **Status and docs** - Run the whole suite and the quality gates, then update the RF-09 row and criteria in `docs/STATUS.md`; note in the PR that RF-07 is a prerequisite and which gates fired.

**Done when:** `api/tests/e2e/test_demo_scenarios.py` and `api/tests/e2e/test_handoff_workers.py` pass (spec Section 7: AC-1 to AC-8, AC-10 to AC-13, AC-15 to AC-17, including `test_scenario7_unlinked_manager_gets_403_before_any_retrieval`, `test_scenario4_second_message_requeries_mcp`, `test_concurrent_messages_same_session_one_409` and `test_scenario1_reaches_simulation_success_through_the_graph`); the two pytest invocations (`../tests` and `tests`), `ruff` and `mypy --strict` are green; `api/tests/e2e/test_demo_scenarios_live.py::test_six_scenarios_with_real_model` exists and is reported as skipped (live pending, owner approval needed).
