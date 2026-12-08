# Evaluation: RF-09 API + workflow

## Cycle 2 of 4: failed evaluation
Date: 2026-12-08
Commit evaluated: b756c33, branch feat/RF-09-api-workflow, base 2ec7258 (code under test = 06f6bd6; `git diff --name-only 06f6bd6..HEAD` lists only `docs/features/RF-09-api-workflow/evidence/live-demo-scenarios.md`)
Judging: model-assisted (complex feature, live checks, fired gates)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite | pass | `ruff check app tests` clean; `mypy --strict app` no issues in 63 files; `pytest tests` 424 passed, 2 skipped (live tier, as designed); `pytest ../tests` 12 passed. Serial, fresh, against `agente_itau_claude_rf09_api`; foundation tests last. Tools came from a throwaway venv (ruff, mypy and the project dependencies) because the machine had none on PATH |
| Named tests exist and ran | pass | Unchanged since cycle 1 (code unchanged); 424 passed |
| Test diff against the base | pass | Unchanged since cycle 1 |
| Architecture contracts | pass | Unchanged since cycle 1 |
| Component Overview | pass with note | Unchanged (`api/tests/http/__init__.py` still absent, minor) |
| Live evidence | accepted, content fails | `evidence/live-demo-scenarios.md` names model `deepseek/deepseek-v4.1-flash-1017`, date 2026-12-08, cost US$0.0017936 (cap 0.30), tokens 4011/2754, commit 06f6bd6 and a shortened output; no key. Not stale (only docs changed since) |

### Live run versus the spec
Spec Section 7 AC-1 requires scenario 1 to reach readiness `READY` with simulation `SUCCESS`, and AC-18 requires "the expected readiness status and route per scenario". The live run gave scenario 1 `NOT_READY` / `INVESTIGATE`. The test passes because it only reports a model-dependent status difference (by design: "reports the difference instead of failing"), but the spec's criteria still name `READY`. A pass of the test is therefore not a pass of AC-1 or AC-18. The cause was not investigated (the evidence points to model extraction quality, RF-12 baseline 0.389).

### Criteria
- ✗ AC-1 scenario 1: live gave NOT_READY, spec requires READY with simulation SUCCESS (fake path passes; the live evidence contradicts the real-model outcome)
- ✓ AC-2 scenario 2: live NOT_READY / INVESTIGATE, no missing `monthly_payment_capacity` topic reported; fake path passes
- ✓ AC-3 scenario 3: live NOT_READY / INVESTIGATE, no missing `declared_monthly_income` topic reported; the "blocking conflict" detail is not asserted live, but it comes from the Go server and is proven in L4 with the real server
- — AC-4 scenario 4: live NOT_READY / INVESTIGATE only; the preserved `REFRESH_SYSTEM` blocker is neither asserted nor reported by the live test. Fake and L4 path passes (`unknown` for the live part)
- ✓ AC-5 scenario 5: live UNSUPPORTED / HUMAN_REFERRAL, as expected
- ✓ AC-6 scenario 6: live NOT_READY (expected), the test asserts `simulation is None`; no approval attributable to the malicious note
- — AC-11 failures and fallback: the live run showed no workflow error but did not exercise a failure path; its spec live link is AC-18, which fails. Fake path passes (`unknown` for the live part)
- ✓ AC-7 to AC-10, AC-12 to AC-17, AC-19: unchanged from cycle 1, tests pass again in this cycle
- ✗ AC-18 live six scenarios: six valid 200 responses, route matches status, tokens and cost within the cap, scenario 5 as expected, but scenario 1 did not reach the expected `READY`

### Gates
- security: fired, approved by the owner (gate approval record, run 2). Recomputed `git diff 2ec7258..HEAD -- <recorded paths> | sha256sum` = 610170f05e7310127ed71c8c60c0dd7b46cbf3b37f5b0c89d0a24e1363b5f130, equal to the record.
- dependencies: fired, approved by the owner. Recomputed hash = 2859ecaa0147522b2357fe68fc15b8afca22f3dd74181bf7fdd7a8fb592da1dd, equal to the record.
- schema, adr, architecture-contract: not fired.

### Findings
1. AC-1 and AC-18 are unmet with the real model: scenario 1 (cus-001, "Quero diminuir a parcela, consigo pagar 1200 por mes.") returned `NOT_READY`, and the spec expects `READY` with simulation `SUCCESS`. Evidence: `evidence/live-demo-scenarios.md`. Options: investigate why the Analyzer did not extract objective and capacity for this message (prompt, schema or model choice) and rerun the live check; or, if `NOT_READY` is acceptable for this model, the owner amends the spec criteria (an owner decision, not the verifier's).
2. The live test cannot fail on a model-dependent status, so a green live test is weaker than AC-1 and AC-18. The spec text allows this, but the criteria were not aligned with it. Worth fixing in the spec.
3. The live test does not assert the `REFRESH_SYSTEM` blocker (scenario 4) or the blocking conflict (scenario 3) named in spec Section 7. A gap in the live evidence, not in the logic.
4. Carried from cycle 1: minor missing `api/tests/http/__init__.py`; RF-10 hand-off (`build_observer`, `wrap_llm`, `set_trace_context`) not wired, expected.

### Soft-fails
- No separate uvicorn process was started; the surface was exercised by the ASGI L4 tests against the real stack (as in cycle 1).
- Lint and test tooling ran from a throwaway venv, not the project's `uv` environment.

### What I did not verify
- Why scenario 1 failed to reach READY, or behavior with any other model.
- The api image build with the frozen lock.
- Real browser or CORS behavior (RF-11).

---

# Earlier cycles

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
