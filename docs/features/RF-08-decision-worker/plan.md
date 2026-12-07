# RF-08. Decision Worker: Implementation Plan

Spec: docs/features/RF-08-decision-worker/spec.md · Complexity: medium · Phases: 3

## Prerequisites

- Features implemented on `main` (STATUS `success`): RF-01 (schema, seed), RF-02 (`get_customer_context`), RF-03 (`validate_decision_readiness`), RF-04 (`simulate_renegotiation`), RF-05 (contracts, `SessionRepository`, MCP client, `Observer`). RF-06 and RF-07 are not needed: RF-08 reads facts from the saved state and never calls RAG or the LLM.
- Work in the worktree `../agente-itau-rf08` on branch `feat/RF-08-decision-worker`; a copied `.env.local` with its own dev port and its own database name (`<project>_claude_rf08_...`) if integration tests need migrations; never touch another session's database.
- The compose stack (`postgres`, `mcp-server`) must be up and seeded for the integration tests; run the heavy checks (`make test`, Go suite) in series, never in parallel.
- No new dependency, migration, environment variable or ADR. The fact conventions of spec Section 6 are a requirement that RF-07 must meet; the spec of RF-07 must cite them.
- Commits: one per phase, English messages in the style of the last commits (`feat(RF-08): phase N ...`), no force-push; the PR is opened only after `verify-feature` sets `success`.
- Live checks: none. No key, no model, no cost cap.

## Phase 1: Pure steps (request, routing, topic catalog)

**Goal:** the three pure functions of steps A and B exist, are typed and are covered by exact-expectation tests, with no I/O.

**Covers:** RF-08 steps A and B; AC-2 (topic content), AC-3 (conflict mapping), AC-6 (routing), AC-7, AC-8 (request from state).

**Steps:**

1. **Package `app.decision`** - Create the package and its public exports so later phases and RF-09 import from one place (spec Section 4).
2. **Readiness request builder** - Translate the validated state into the readiness request: confirmation flags from the facts, capacity and conditions from their facts, conflicts mapped, capped and cleaned, malformed facts treated as absent (spec Section 1 rules, Section 6 fact conventions).
3. **Routing** - Add the `Route` enum and the exhaustive `match/case` over the readiness status, with a default that raises.
4. **Topic catalog and `build_topics`** - Write the static pt-BR catalog and the function that turns `ASK_CUSTOMER` blockers into deduplicated topics, preserves the other blockers untouched and converts unknown ones to `HUMAN_REVIEW`.
5. **Test builders** - Add the fictional state builders for the five demo customers and the shared fakes used by every later phase.

**Done when:** `api/tests/decision/test_readiness_input.py`, `test_routing.py` and `test_investigation.py` pass (spec Section 7: AC-2 catalog test, AC-3 mapping test, AC-6 routing tests, AC-7, AC-8 request tests); `ruff` and `mypy --strict` are clean.

## Phase 2: Simulation request and response

**Goal:** the simulation request and result checks, the Response Builder, the Response Validation and the controlled failure exist and are tested without any network.

**Covers:** RF-08 steps C, D and E; AC-1 (response shape), AC-5 (referral shape), AC-6 (failure shape), AC-8 (simulation), AC-9.

**Steps:**

6. **Simulation request and validation** - Build the simulation request from the state and the readiness result, fail clearly when a `READY` case lacks an input, check the result against what was sent, and map non-success statuses to response errors.
7. **Response builder** - Assemble the `DecisionResponse` for each route (topics and pending blockers, simulation, referral, evidence copied from the state, versions).
8. **Response validation** - Implement the rules RV1 to RV7 as a function that returns the violated rule ids, so the worker can both log and fall back.
9. **Controlled failure** - Build the valid failure response with the synthetic `ERROR` readiness and fixed safe messages, reused by every failure path.

**Done when:** `api/tests/decision/test_simulation.py` and `test_response.py` pass (spec Section 7: AC-1 `test_ready_success_response_shape`, AC-5 `test_unsupported_has_referral_and_no_topics`, AC-6 `test_failure_response_is_valid_and_has_synthetic_readiness`, AC-8 simulation tests, AC-9 response tests); the full `api/tests` run and `ruff`/`mypy --strict` are clean.

## Phase 3: Worker, events, persistence and hand-off

**Goal:** `DecisionWorker.run` runs steps A to F end to end against fakes and against the real Go server and database, emits the events and persists the decision before returning.

**Covers:** RF-08 step F and the whole feature; AC-1 to AC-12.

**Steps:**

10. **`DecisionWorker`** - Orchestrate readiness, routing, the topic or simulation branch, response build and validation, mapping every client error to the controlled failure and letting only the session errors escape.
11. **Persistence** - Save the decision with the state's version before returning, for every outcome, and let a version conflict propagate without returning a response.
12. **Events** - Emit `readiness.result`, `routing.decision`, `investigation.result`, `simulation.result` and `response.validation` with the keys of spec Section 6, correlated by `trace_id` and free of text and amounts.
13. **Worker tests with fakes** - Cover call order, no simulation unless `READY`, failures at either call, persist order and conflict, repeated runs and the `DECISION`-only tool use.
14. **Hand-off tests** - Drive the real Go server (RF-02, RF-03, RF-04 through the RF-05 client) and the real `sessions` table with the five demo customers and the unlinked manager.
15. **Status and docs** - Run the whole suite and the quality gates, then update the RF-08 row and criteria in `docs/STATUS.md`; note in the PR that RF-07 must write the `conditions_version` and `contract_id` facts.

**Done when:** `api/tests/decision/test_worker.py`, `test_events.py` and `test_handoff_go_server.py` pass (spec Section 7: AC-1 to AC-12, including `test_handoff_go_server.py::test_cus001_ready_and_simulation_success`, `::test_cus004_second_run_requeries` and `::test_decision_persisted_and_readable_by_session_repository`); the two pytest invocations (`../tests` and `tests`), `ruff` and `mypy --strict` are green.
