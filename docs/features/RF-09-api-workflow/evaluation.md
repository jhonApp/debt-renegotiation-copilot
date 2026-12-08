# Evaluation: RF-09 API + workflow

## Cycle 1 of 4: not verified against a real provider
Date: 2026-12-08
Commit evaluated: dddbc86, branch feat/RF-09-api-workflow, base 2ec7258
Judging: model-assisted (complex feature, live checks, fired gates)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass | `ruff check app tests` clean; `mypy --strict app` clean (63 files); `pytest tests` 424 passed, 2 skipped (both documented live tests); `pytest ../tests` 12 passed. Run serially, fresh, from `api/` |
| Named tests exist and ran | pass | Every test id named in spec Section 7 (AC-1 to AC-19) exists. api tests were matched against `--collect-only` and all ran (424 passed). The two `tests/foundation/test_repo_hygiene.py` tests exist (checked by `def`) and ran in `../tests`. The only skips are the live tier |
| Test diff against the base | pass | `base..HEAD` over test files only adds (no deleted or edited assertions). `test_config.py` +36 and `test_repo_hygiene.py` +12 are pure additions. New skip markers: `skipif` in `test_demo_scenarios_live.py` (the documented live-tier skip) and `skipif(BASH is None)` in `test_live_target.py` (needs a working bash) |
| Architecture contracts | pass | No architecture-test config in the diff. ADR-009 layering holds: `app/http` and `app/workflow` import no adapter or worker. The only `psycopg` use is the `PostgresLinkChecker` adapter in `http/links.py`, as the spec places it. Workers and adapters are wired only in `app/composition.py` |
| Component Overview | pass with a note | Every listed file exists with the stated role. Extra module `api/app/http/deps.py` (not listed, a small helper). `api/tests/http/__init__.py` is listed but absent. Tests collect and run without it, and no basename collides (finding 2) |
| Live evidence | pending | No `evidence/live-*.md` in the feature folder. Not run: no owner approval for this run |

### Criteria
- — AC-1 scenario 1 (live pending: no evidence; fake path passes: `test_scenario1_happy_path_ready_and_simulation`, `test_success_returns_decision_response_and_trace_header`)
- — AC-2 scenario 2 (live pending; fake path passes: `test_scenario2_missing_capacity_gives_capacity_topic`)
- — AC-3 scenario 3 (live pending; fake path passes: `test_scenario3_income_conflict_gives_clarification_topic`)
- — AC-4 scenario 4 (live pending; fake path passes: `test_scenario4_stale_balance_preserves_refresh_system`, `::test_scenario4_second_message_requeries_mcp`)
- — AC-5 scenario 5 (live pending; fake path passes: `test_scenario5_unsupported_human_referral`)
- — AC-6 scenario 6 (live pending; fake path passes: `test_scenario6_malicious_document_is_data_not_instruction`)
- ✓ AC-7 scenario 7, 403 before any retrieval (`test_scenario7_unlinked_manager_gets_403_before_any_retrieval` asserts 0 session loads and saves, 0 MCP calls, 0 RAG searches, 0 LLM arrivals and an identical body for unlinked and unknown customer; unit `test_auth.py` spies; code: `routes.py` runs `authorize` before `runner.run`)
- ✓ AC-8 401 and session-customer 403 (`test_auth.py`, `test_errors.py::test_session_customer_mismatch_is_403`, e2e `test_session_of_another_customer_is_403_without_downstream_calls`)
- ✓ AC-9 error mapping, fixed messages (`test_errors.py`, `test_messages.py::test_invalid_trace_id_header_is_replaced`)
- ✓ AC-10 linear graph, run events, one trace id (`workflow/test_graph.py`, `workflow/test_run_events.py`, e2e `test_one_trace_id_across_all_events_of_a_run`)
- — AC-11 workflow failures and fallback (live pending; fake path passes: `test_app_error_in_node_ends_run_with_error_event`, `test_fallback_analysis_still_reaches_decision`, e2e `test_llm_unavailable_still_returns_decision_from_fallback_state`)
- ✓ AC-12 hand-off RF-07 to RF-08 through the real graph (`test_handoff_workers.py`, 3 passed; real `ContextWorker` and `DecisionWorker` in `e2e/conftest.py`, only the LLM is faked; the test checks Go received a request built from the saved facts and simulation `SUCCESS`)
- ✓ AC-13 debug routes (`test_debug.py`, e2e `test_debug_run_shows_steps_routes_and_statuses`)
- ✓ AC-14 CORS (`test_cors.py`)
- ✓ AC-15 composition and demo readiness (`test_composition.py`, e2e `test_seed_corpus_is_auto_ingested_on_empty_database`)
- ✓ AC-16 concurrency, one 409 (e2e `test_concurrent_messages_same_session_one_409`)
- ✓ AC-17 privacy (`test_privacy.py`, e2e `test_scenario_run_events_have_no_message_text`)
- — AC-18 live, six scenarios with the real model (live pending: no evidence; `test_six_scenarios_with_real_model` skipped as designed)
- ✓ AC-19 configuration, packaging, quality (`test_config.py`, `test_repo_hygiene.py`, `test_live_target.py`, `test_langgraph_is_importable`, `test_quality.py`)

### Application run
- HTTP surface: exercised through the L4 tests (`httpx.AsyncClient(ASGITransport(app))` over the real Go MCP server, real Postgres `agente_itau_claude_rf09_api`, real RAG). No separate uvicorn process was started (see Soft-fails). The shared `debt-renegotiation-copilot-*` containers were left untouched.
- Verification script: not applicable (no UI; spec Section 7).

### Gates
- security: fired, approved by the owner on 2026-12-08 (gate approval record, run 2). Recomputed `git diff 2ec7258..HEAD -- api/app/http api/app/config.py api/app/errors.py .env.example docker-compose.yml | sha256sum` = 610170f05e7310127ed71c8c60c0dd7b46cbf3b37f5b0c89d0a24e1363b5f130, equal to the record.
- dependencies: fired, approved by the owner on 2026-12-08. Recomputed hash for `api/pyproject.toml api/uv.lock` = 2859ecaa0147522b2357fe68fc15b8afca22f3dd74181bf7fdd7a8fb592da1dd, equal to the record.
- schema, adr, architecture-contract: not fired.

### Findings
1. Live checks pending: AC-1 to AC-6, AC-11 and AC-18 have no `evidence/live-*.md`. Their fake-LLM paths pass. The owner must run the live check (`make live` with `LIVE_APPROVED=1`) and commit the evidence.
2. Minor Component Overview deviation: `api/tests/http/__init__.py` is listed in spec Section 4 but absent. Not a failure, since the tests collect and run. Fix hint: add the empty file if the project wants package-style test ids.
3. Note (not a failure): RF-09 does not call `build_observer`, `wrap_llm` or `set_trace_context` (`grep` over `api/app` finds none). This is the RF-10 hand-off, expected later. Observers today are `JsonLinesObserver` plus `InMemoryRunStore`.
4. Note: `/debug/metrics` is aggregate by design, as the spec says, and is not filtered by manager.

### Soft-fails
- The app was not started as a separate uvicorn server on its own port. The spec's runtime surface was covered by the ASGI L4 tests against the real stack. The running `debt-renegotiation-copilot-api-1` container belongs to another session and was not used.
- The foundation tests (`../tests`, which run compose up) were run last; they passed and no contention occurred.

### What I did not verify
- Behavior with a real LLM provider (all live criteria).
- A real browser against CORS (RF-11) and real network latency.
- That the api image builds with the frozen lock (reported by the implementer only; not re-run here).
- Go server internals (RF-02 to RF-04) beyond what the L4 tests reach.
