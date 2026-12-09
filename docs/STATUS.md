# Feature status

Central state of the project. Updated by `spec-writer`, `implement-feature` and `verify-feature`. Read it first when starting a session. A feature is done only when `verify-feature` sets `success`.
Format: see `~/.claude/skills/spec-writer/status-template.md`.

| ID | Feature | Wave | Depends on | Spec | Phases | Criteria | Live | Status | Verified at |
|---|---|---|---|---|---|---|---|---|---|
| RF-01 | Foundation | 0 | none | yes | 3/3 | 7/7 | n/a | success | 2026-12-07 b4cd543 |
| RF-02 | MCP get_customer_context | 1 | RF-01 | yes | 3/3 | 8/8 | n/a | success | 2026-12-07 7a89cb5 |
| RF-03 | MCP validate_decision_readiness | 1 | RF-01, RF-02 | yes | 3/3 | 12/12 | n/a | success | 2026-12-07 0bf49c9 |
| RF-04 | MCP simulate_renegotiation | 1 | RF-01, RF-02 | yes | 3/3 | 11/11 | n/a | success | 2026-12-07 76c3d9f |
| RF-05 | Python core | 1 | RF-01 | yes | 4/4 | 13/13 | n/a | success | 2026-12-07 3d856cf |
| RF-06 | RAG | 1 | RF-01 | yes | 3/3 | 10/10 | n/a | success | 2026-12-07 37d7130 |
| RF-07 | Context Intelligence Worker | 2 | RF-02, RF-05, RF-06 | yes | 4/4 | 16/16 | passed | success | 2026-12-07 6e55358 |
| RF-08 | Decision Worker | 2 | RF-03, RF-04, RF-05 | yes | 3/3 | 12/12 | n/a | success | 2026-12-07 d825ebb |
| RF-09 | API + workflow | 3 | RF-07, RF-08 | yes | 4/4 | 19/19 | passed | success | 2026-12-08 ec9e6d2 |
| RF-10 | Observability adapters (optional) | 5 | RF-05, RF-07 | yes | 3/3 | 10/10 | passed | success | 2026-12-09 2898064 |
| RF-11 | Manager Workspace | 4 | RF-09 | yes | 4/4 | 19/19 | passed | success | 2026-12-09 cf7335e |
| RF-12 | Evals | 4 | RF-06, RF-07 | yes | 4/4 | 13/13 | passed | success | 2026-12-08 aa04f0b |
| RF-13 | Manager Workspace visual redesign | 5 | RF-11 | yes | 3/3 | 14/14 | n/a | success | 2026-12-09 95a8cd3 |
| RF-14 | Evals sync to Langfuse (optional) | 5 | RF-10, RF-12 | yes | 3/3 | 7/9 | pending | success | 2026-12-09 ba0c05d |
| RF-15 | Manager Workspace prototype fidelity | 6 | RF-13 | yes | 4/4 | 16/16 | n/a | success | 2026-12-09 d8e57e8 |
| RF-16 | Langfuse step-level tracing (optional) | 6 | RF-09, RF-10 | yes | 4/4 | 12/12 | passed | success | 2026-12-09 07d1777 |
| RF-17 | Conversational semantic memory (optional) | 6 | RF-05, RF-06, RF-07 | yes | 0/4 | 0/14 | n/a | spec ready | none |

## Criteria

### RF-01. Foundation
Last run: 2026-12-07, commit b4cd543
- ✓ AC-1 compose up starts four healthy services (tests/foundation/test_stack_smoke.py::test_compose_services_healthy)
- ✓ AC-2 migrate and seed are idempotent (tests/foundation/test_db_schema.py::test_migrate_and_seed_are_idempotent)
- ✓ AC-3 seed counts and corpus (tests/foundation/test_db_schema.py::test_seed_counts_and_scenarios, ::test_corpus_files_front_matter)
- ✓ AC-4 .env.example complete (tests/foundation/test_repo_hygiene.py::test_env_example_has_required_variables)
- ✓ AC-5 env files ignored, no inline secrets (tests/foundation/test_repo_hygiene.py::test_env_files_are_gitignored, ::test_compose_has_no_inline_secrets)
- ✓ AC-6 mcp_ro cannot write domain tables (tests/foundation/test_db_schema.py::test_mcp_ro_cannot_write_domain_tables)
- ✓ AC-7 vector dimension and money types (tests/foundation/test_db_schema.py::test_vector_dimension_and_money_types)

### RF-02. MCP get_customer_context
Last run: 2026-12-07, commit 7a89cb5
- ✓ AC-1 linked manager receives full context with as_of and source (mcptools::TestGetCustomerContext_Authorized_ReturnsFullContext, customer::TestService_GetContext_AssemblesContext, repository::TestIntegration_LoadContext_Cus001)
- ✓ AC-2 unlinked manager or unknown customer gets NOT_AUTHORIZED (authz::TestCheck, mcptools::TestGetCustomerContext_NotLinked_ReturnsNotAuthorized, ::TestGetCustomerContext_UnknownCustomer_ReturnsNotAuthorized, repository::TestIntegration_IsLinked_Mgr002Denied)
- ✓ AC-3 bad arguments return INVALID_ARGS (mcptools::TestGetCustomerContext_InvalidArgs)
- ✓ AC-4 stale data returns age without error (customer::TestService_GetContext_StaleDataReportsAgeWithoutError, repository::TestIntegration_StaleCustomerCus004)
- ✓ AC-5 money is integer cents (mcptools::TestGetCustomerContext_MoneyIsIntegerCents)
- ✓ AC-6 same trace_id in events, no content in logs (mcptools::TestToolLogs_ShareTraceIDAndOmitContent, obs::TestLogger_CommonFields)
- ✓ AC-7 server cannot write (repository::TestIntegration_PoolCannotWrite)
- ✓ AC-8 tools/list exposes only get_customer_context (mcptools::TestServer_ListsOnlyGetCustomerContext)

### RF-03. MCP validate_decision_readiness
Last run: 2026-12-07, commit 0bf49c9
- ✓ AC-1 happy path returns READY with all rules PASS (mcptools::TestValidateReadiness_Cus001_Ready, readiness::TestService_Validate_HappyPath, mcptools::TestIntegration_Readiness_Cus001Ready)
- ✓ AC-2 missing or unconfirmed objective/capacity gives NOT_READY with MISSING_FIELD/ASK_CUSTOMER (readiness::TestR4_R5_ObjectiveAndCapacity, mcptools::TestValidateReadiness_Cus002_MissingCapacity, ::TestIntegration_Readiness_Cus002MissingCapacity)
- ✓ AC-3 blocking conflict becomes CONTRADICTION/ASK_CUSTOMER (readiness::TestConflicts_BlockingBecomesContradiction, mcptools::TestIntegration_Readiness_Cus003IncomeConflict)
- ✓ AC-4 stale balance gives STALE_DATA/REFRESH_SYSTEM, boundary in seconds (readiness::TestR2_BalanceAgeBoundary, ::TestService_Validate_StaleBalance, repository::TestIntegration_ReadinessFacts_Cus004Stale, mcptools::TestIntegration_Readiness_Cus004StaleBalance)
- ✓ AC-5 unsupported journey gives UNSUPPORTED with no blockers (readiness::TestService_Validate_Unsupported, mcptools::TestIntegration_Readiness_Cus005Unsupported)
- ✓ AC-6 unlinked manager, unknown customer or foreign contract gets NOT_AUTHORIZED (mcptools::TestValidateReadiness_NotLinked_ReturnsNotAuthorized, ::TestValidateReadiness_UnknownCustomer_ReturnsNotAuthorized, ::TestValidateReadiness_ContractOfAnotherCustomer_ReturnsNotAuthorized, ::TestIntegration_Readiness_Mgr002Denied)
- ✓ AC-7 bad arguments return INVALID_ARGS before any DB call (mcptools::TestValidateReadiness_InvalidArgs)
- ✓ AC-8 R3 conditions version and ERROR without active conditions (readiness::TestR3_ConditionsVersion, ::TestService_Validate_NoActiveConditions_ReturnsError)
- ✓ AC-9 R1 contract resolution (readiness::TestR1_ContractResolution)
- ✓ AC-10 all blockers, fixed precedence, deterministic output (readiness::TestEvaluate_AggregatesAllBlockers, ::TestEvaluate_StatusPrecedence, ::TestEvaluate_Deterministic)
- ✓ AC-11 same trace_id, rule ids in logs, no content, DB failure is INTERNAL (mcptools::TestValidateReadinessLogs_ShareTraceIDAndOmitContent, ::TestValidateReadiness_DBFailure_ReturnsInternal)
- ✓ AC-12 both tools listed only when wired, config limit, pool cannot write (mcptools::TestServer_ListsBothTools, ::TestServer_ListsOnlyGetCustomerContext, config::TestLoad_BalanceMaxAge, repository::TestIntegration_PoolCannotWrite)

### RF-04. MCP simulate_renegotiation
Last run: 2026-12-07, commit 76c3d9f (verify cycle 2: success)
- ✓ AC-1 reference case A/B, SUCCESS (simulation::TestCalculate_ReferenceCaseAandB, mcptools::TestSimulateRenegotiation_Cus001_Success, ::TestIntegration_Simulation_Cus001Success)
- ✓ AC-2 installment rounds up, overflow is an error (simulation::TestCalculate_InstallmentRoundsUp, ::TestCalculate_OverflowIsError)
- ✓ AC-3 fits_capacity is only an indicator (simulation::TestService_Simulate_NoScenarioExcludedByCapacity)
- ✓ AC-4 stale conditions_version gives STALE_CONTEXT (simulation::TestService_Simulate_StaleConditionsVersion, mcptools::TestIntegration_Simulation_StaleConditionsVersion)
- ✓ AC-5 ERROR cases and precedence (simulation::TestService_Simulate_ErrorCases, ::TestService_Simulate_StatusPrecedence, repository::TestIntegration_SimulationFacts_Cus004Stale, mcptools::TestIntegration_Simulation_Cus004StaleBalance, ::TestIntegration_Simulation_Cus005Unsupported)
- ✓ AC-6 NO_SCENARIOS (simulation::TestService_Simulate_NoScenarios)
- ✓ AC-7 NOT_AUTHORIZED for unlinked, unknown customer, foreign contract (mcptools::TestSimulateRenegotiation_NotLinked_ReturnsNotAuthorized, ::_UnknownCustomer_ReturnsNotAuthorized, ::_ContractOfAnotherCustomer_ReturnsNotAuthorized, repository::TestIntegration_SimulationFacts_ForeignContract, mcptools::TestIntegration_Simulation_Mgr002Denied)
- ✓ AC-8 INVALID_ARGS (mcptools::TestSimulateRenegotiation_InvalidArgs)
- ✓ AC-9 logs share trace_id, no amounts; DB failure is INTERNAL (mcptools::TestSimulationLogs_ShareTraceIDAndOmitAmounts, ::TestSimulateRenegotiation_DBFailure_ReturnsInternal)
- ✓ AC-10 money is integer cents, golden file (mcptools::TestSimulateRenegotiation_MoneyIsIntegerCents, ::TestSimulateRenegotiation_Cus001_Success)
- ✓ AC-11 tools/list exposes three tools; RF-02/RF-03 server tests unchanged (mcptools::TestServer_ListsAllThreeTools, ::TestServer_ListsOnlyGetCustomerContext, ::TestServer_ListsBothTools, repository::TestIntegration_PoolCannotWrite)
Verified: Go suite (vet + integration) passed, live /mcp call returned the expected SUCCESS, STALE_CONTEXT and NOT_AUTHORIZED, Python foundation suite 11 passed. Details: docs/features/RF-04-mcp-simulate-renegotiation/evaluation.md

### RF-05. Python core
Last run: 2026-12-07, commit 3d856cf (verify cycle 1: success)
- ✓ AC-1 contracts validate and reject (api/tests/contracts/test_contracts.py: test_message_request_limits, test_models_are_frozen, test_money_fields_reject_floats_and_bools, test_analysis_output_requires_evidence_refs, test_decision_response_simulation_requires_ready, test_decision_response_versions_must_match, test_contract_json_schema_snapshots)
- ✓ AC-2 Go golden JSON of the three tools parses, unknown field rejected (test_go_golden_fixtures.py)
- ✓ AC-3 new session v0, first save v1, round trip, decision saved (test_session_repository.py)
- ✓ AC-4 optimistic lock: stale version conflicts, concurrent writers, concurrent first insert (test_session_repository.py)
- ✓ AC-5 session of another customer rejected (test_load_rejects_session_of_another_customer)
- ✓ AC-6 allowlist per role, TOOL_NOT_ALLOWED before I/O (test_allowlist.py, test_client.py::test_disallowed_tool_raises_before_network)
- ✓ AC-7 arguments validated, ids injected from CallContext (test_client.py)
- ✓ AC-8 bounded retries, domain errors not retried, error mapping, CONTRACT_VIOLATION (test_client.py)
- ✓ AC-9 real Go server: context, unauthorized, readiness READY, simulation A/B (test_client_against_go_server.py)
- ✓ AC-10 events share trace_id and common fields, valid JSON lines, forbidden keys dropped (test_observer.py)
- ✓ AC-11 store keeps 200 runs, queries, metrics (test_store.py)
- ✓ AC-12 trace_id sent by Python appears in the Go logs (test_trace_id_reaches_go_logs.py)
- ✓ AC-13 configuration validated, ruff and mypy --strict pass (test_config.py, test_quality.py)
Verified: ruff and mypy --strict clean, api/tests 69 passed, tests/foundation 11 passed, security and dependencies gates approved by the owner (hashes matched). Details: docs/features/RF-05-python-core/evaluation.md

### RF-08. Decision Worker
Last run: 2026-12-07, commit d825ebb (verify-feature, cycle 1)
- ✓ AC-1 scenario 1 READY then simulation SUCCESS, persisted (test_worker.py::test_ready_calls_readiness_then_simulation_in_order, test_response.py::test_ready_success_response_shape, test_handoff_go_server.py::test_cus001_ready_and_simulation_success)
- ✓ AC-2 missing capacity gives the capacity topic, no simulation (test_investigation.py::test_missing_capacity_gives_capacity_topic_with_question, test_worker.py::test_not_ready_never_calls_simulation, test_handoff_go_server.py::test_cus002_missing_capacity_gives_capacity_topic)
- ✓ AC-3 income conflict gives a clarification topic (test_readiness_input.py::test_conflicts_mapped_capped_and_invalid_fields_dropped, test_investigation.py::test_income_contradiction_topic, test_handoff_go_server.py::test_cus003_income_conflict_gives_clarification_topic)
- ✓ AC-4 stale balance preserved in pending_blockers, next run re-queries (test_investigation.py::test_only_ask_customer_become_topics_others_preserved, test_worker.py::test_second_run_calls_mcp_again, test_handoff_go_server.py::test_cus004_*)
- ✓ AC-5 unsupported gives HUMAN_REFERRAL, no topics or simulation (test_response.py::test_unsupported_has_referral_and_no_topics, test_worker.py::test_unsupported_and_error_never_call_simulation, test_handoff_go_server.py::test_cus005_unsupported_human_referral)
- ✓ AC-6 exhaustive routing, MCP failures become controlled failures (test_routing.py, test_worker.py::test_mcp_failure_returns_controlled_failure, ::test_simulation_mcp_failure_keeps_readiness_and_reports_error, test_handoff_go_server.py::test_unlinked_manager_gets_controlled_failure)
- ✓ AC-7 topic catalog, dedupe, unknown blockers to HUMAN_REVIEW (test_investigation.py)
- ✓ AC-8 simulation request from state only, result checked against what was sent (test_readiness_input.py, test_simulation.py)
- ✓ AC-9 response validation RV1..RV7 and fallback (test_response.py::test_validation_rejects_each_violation, test_worker.py::test_invalid_response_after_build_falls_back)
- ✓ AC-10 decision saved with the state version before return, conflict propagates, real round trip (test_worker.py, test_handoff_go_server.py::test_decision_persisted_and_readable_by_session_repository)
- ✓ AC-11 events share one trace_id, no text or amounts (test_events.py)
- ✓ AC-12 only DECISION tools are called (test_worker.py::test_only_decision_tools_are_called)
Verified: ruff and mypy --strict clean, api/tests 153 passed (8 integration against the real Go server and Postgres), tests 11 passed, security gate approved by the owner (hash matched). Details: docs/features/RF-08-decision-worker/evaluation.md

### RF-06. RAG
Last run: 2026-12-07, commit 37d7130 (verify cycle 1: success)
- ✓ AC-1 parsing and chunking rules (api/tests/rag/test_chunking.py)
- ✓ AC-2 embedding dimension guard, deterministic fake, real model 384 dimensions (test_embedding_provider.py)
- ✓ AC-3 seed corpus ingested: 23 documents, metadata and 384-dimension embeddings (test_ingest.py::test_seed_corpus_is_ingested)
- ✓ AC-4 ingest idempotent, replaces, prunes, atomic per document (test_ingest.py)
- ✓ AC-5 top-K ordered with scores, customer isolation, institutional documents (test_search.py)
- ✓ AC-6 empty result is not an error, invalid arguments before embedding (test_search.py)
- ✓ AC-7 Recall@3 guard with the real model: 0.9 on 10 queries, threshold 0.8 (test_recall_real_model.py::test_recall_at_3_guard)
- ✓ AC-8 malicious document returned as plain data (test_recall_real_model.py::test_malicious_document_is_returned_as_plain_data)
- ✓ AC-9 rag.search events without query or content, rag-empty rate, rag.ingest summary (test_search.py, test_ingest.py::test_ingest_emits_summary_event)
- ✓ AC-10 settings validated, ruff and mypy --strict pass (test_config.py, test_quality.py)
Verified: ruff and mypy --strict clean, api/tests 105 passed, tests/foundation 11 passed, Go suite ok, security, dependencies and adr gates approved (hashes matched). Details: docs/features/RF-06-rag/evaluation.md

### RF-07. Context Intelligence Worker
Last run: 2026-12-07, commit 6e55358 (verify cycle 2: success)
- ✓ AC-1 steps 1 to 4, MCP facts and untrusted blocks, role CONTEXT only (test_builder.py, test_worker.py::test_steps_run_in_order, ::test_only_context_tool_is_called)
- ✓ AC-2 validator counts and event (test_validator.py)
- ✓ AC-3 input guardrails: budget, injection removal, delimiting, minimization (test_guardrails_input.py)
- ✓ AC-4 LLM port and adapters (test_openrouter_client.py, test_fake_client.py, test_config.py; live evidence passed)
- ✓ AC-5 output guardrails and one retry (test_guardrails_output.py, test_worker.py; live evidence passed)
- ✓ AC-6 scenario 1 facts (test_consolidate.py, test_handoff_real_stack.py::test_scenario1_facts_extracted_cus001; live evidence passed)
- ✓ AC-7 scenario 2 capacity gap (test_consolidate.py, test_handoff_real_stack.py::test_scenario2_capacity_gap_cus002)
- ✓ AC-8 scenario 3 income conflict (test_consolidate.py, test_handoff_real_stack.py::test_scenario3_income_conflict_cus003)
- ✓ AC-9 scenario 6 malicious doc-004 removed (test_worker.py::test_malicious_chunk_never_reaches_the_llm_request, test_handoff_real_stack.py::test_scenario6_malicious_doc004_removed_and_not_obeyed)
- ✓ AC-10 one save with the lock, conflict propagates, mismatch escapes, concurrent runs (test_worker.py, test_handoff_real_stack.py::test_concurrent_runs_one_wins_one_conflicts)
- ✓ AC-11 failures keep the last valid state (test_worker.py, test_handoff_real_stack.py::test_unlinked_manager_keeps_state_and_never_calls_llm)
- ✓ AC-12 events, privacy and metrics (test_events.py)
- ✓ AC-13 RF-08 fact conventions, provider side (test_fact_conventions.py)
- ✓ AC-14 hand-off with the real Go server, Postgres and RAG (test_handoff_real_stack.py, 6 passed)
- ✓ AC-15 Analyzer with the real model (test_analyzer.py; live: evidence/live-analyzer.md, deepseek/deepseek-v4.1-flash-1017, US$ 0.00032496, commit 3cbe192, 1 passed)
- ✓ AC-16 settings validated, ruff and mypy --strict pass (test_config.py, test_quality.py)
Verified: ruff and mypy --strict clean, api/tests 316 passed and 1 skipped (live), ../tests 11 passed, security and dependencies gates approved by the owner (hashes matched); live evidence accepted and not stale (3cbe192..HEAD touches only evidence). Details: docs/features/RF-07-context-worker/evaluation.md

### RF-09. API + workflow
Last run: 2026-12-08, commit ec9e6d2 (verify-feature, cycle 3)
- ✓ AC-1 scenario 1 happy path (live READY / SIMULATE with simulation SUCCESS; test_scenario1_happy_path_ready_and_simulation)
- ✓ AC-2 scenario 2 missing capacity (live and test_scenario2_missing_capacity_gives_capacity_topic)
- ✓ AC-3 scenario 3 income conflict (live asserts the blocking conflict; fake test passes)
- ✓ AC-4 scenario 4 stale balance (live asserts the REFRESH_SYSTEM blocker; fake tests pass)
- ✓ AC-5 scenario 5 unsupported journey (live HUMAN_REFERRAL; fake test passes)
- ✓ AC-6 scenario 6 malicious document (live NOT_READY, no simulation; fake test passes)
- ✓ AC-7 scenario 7 unlinked manager gets 403 before any retrieval (e2e, http/test_auth.py)
- ✓ AC-8 401 and session-customer 403 (http/test_auth.py, http/test_errors.py)
- ✓ AC-9 error mapping and fixed messages (http/test_errors.py, http/test_messages.py)
- ✓ AC-10 linear graph, run events, one trace id (workflow tests)
- ✓ AC-11 workflow failures and fallback (workflow tests, new retry tests, live run valid)
- ✓ AC-12 hand-off RF-07 to RF-08 through the real graph (e2e/test_handoff_workers.py)
- ✓ AC-13 debug routes (http/test_debug.py)
- ✓ AC-14 CORS (http/test_cors.py)
- ✓ AC-15 composition root and demo readiness (test_composition.py)
- ✓ AC-16 concurrency one 409 (e2e)
- ✓ AC-17 privacy (http/test_privacy.py)
- ✓ AC-18 live check, six scenarios (f5aadd5, US$0.003189, 1 passed, expected status and route per scenario)
- ✓ AC-19 configuration, packaging and quality (test_config.py, test_repo_hygiene.py, test_live_target.py, test_quality.py)
Open for the owner: RF-07 spec documents 800 tokens and ctx-analyzer-v1 (code now 1600, v2); RF-12 baseline predates the new prompt. Security and dependencies gates approved, hashes match. Details: docs/features/RF-09-api-workflow/evaluation.md

### RF-11. Manager Workspace
Last run: 2026-12-09, commit cf7335e (verify-feature, cycle 4 of 4; code under test 04d8f64; browser V1-V13 from cycle 3 on identical code)
- ✓ AC-1 disclaimer in every state and inside the scenarios panel (DisclaimerBanner.test, ScenariosPanel.test, browser V1, V3, V5, V9)
- ✓ AC-2 simulated authentication, free id validated (Header.test, client.test, browser V2)
- ✓ AC-3 conversation, counter, loading, new conversation (ConversationPanel.test, reducer.test, browser V3)
- ✓ AC-4 facts, hypotheses and conflicts distinct (EvidencePanel.test, browser V3, V6)
- ✓ AC-5 readiness and topics (TopicsPanel.test, ReadinessPanel.test, browser V4, V6, V7)
- ✓ AC-6 scenarios in BRL, no hidden scenario, no numbers unless SUCCESS (ScenariosPanel.test, money.test, browser V3)
- ✓ AC-7 unsupported journey (ReadinessPanel.test, browser V8)
- ✓ AC-8 403 renders no data (errors.test, ErrorBanner.test, browser V9)
- ✓ AC-9 error and timeout mapping, no automatic retry (errors.test, client.test, ErrorBanner.test)
- ✓ AC-10 human review client-side, corrections (HumanReviewPanel.test, EvidencePanel.test, browser V10)
- ✓ AC-11 debug panel (DebugPanel.test, useDebugRun.test, browser V11 including the 404 case)
- ✓ AC-12 untrusted text as text (EvidencePanel.test, TopicsPanel.test, no-raw-html.test, browser V12)
- ✓ AC-13 fixtures valid against the real contracts (test_web_fixtures.py, client.test)
- ✓ AC-14 build arg, encoding, CORS from the web origin (env.test, encoding.test, test_repo_hygiene.py, browser V1)
- ✓ AC-15 privacy and hygiene (storage.test, no-raw-html.test, bundle.test, client.test)
- ✓ AC-16 health line (useHealth.test, Header.test, browser V1 and API stopped)
- ✓ AC-17 seven scenarios through the real stack in the browser (V3 to V9, V12; real MCP, Postgres and RAG, fake model)
- ✓ AC-18 accessibility basics (App.test, ConversationPanel.test, browser V13)
- ✓ AC-19 live check LV-1 (run 2 on 1658495, same code as HEAD: L1 to L5 pass, 0 console errors, cost about US$0.005; an 18 s run completed under the 60 s timeout; a first send above 15 s was not observed)
Open for the owner: stack smoke not run by the verifier (shared compose project): accept the green PR `stack` CI check in your own words to set `success`, or have it run on a clean environment. Cycle limit reached (4 of 4). Details: docs/features/RF-11-manager-workspace/evaluation.md Closed 2026-12-09 by the owner (typed in chat: "marque o RF-11 como success com base no CI"): the stack smoke, updated to the SPA shell in 8576fa0, ran green in the PR #31 `stack` CI check (3m18s) together with CodeQL and the other checks, so the soft-fail is resolved.

### RF-13. Manager Workspace visual redesign
Last run: 2026-12-09, commit 95a8cd3 (verify-feature, cycle 1 of 4; web 116 tests, api contracts 25, browser V1-V9 re-run on a private stack with the fake model)
- ✓ AC-1 tokens, orange never text, 4.5:1 (tokens.test; browser: min 5.00:1 over every text node of 11 frames x 2 widths, zero orange text)
- ✓ AC-2 self-hosted font, no third-party request (fonts.test; browser: origins only web and API, both woff2 200, Hanken Grotesk loaded)
- ✓ AC-3 desktop 1440, 360/584/400 and full-width debug footer (browser V4, V6)
- ✓ AC-4 tablet 1024, 300/652 and scenarios on the full row, no horizontal scroll (browser V4, V6)
- ✓ AC-5 status chip and rule donut (visuals.test, StatusChip.test, RuleDonut.test; browser: READY 5/5, NOT_READY 4/5, none for UNSUPPORTED)
- ✓ AC-6 capacity bar on a common scale, no number (visuals.test, CapacityBar.test; browser: fill 83.3333% and 49.2424%, mark 60.6061%, label from fits_capacity)
- ✓ AC-7 scenarios in BRL with big installment and disclaimer inside (money.test, ScenariosPanel.test; browser V4)
- ✓ AC-8 evidence and topics (EvidencePanel.test, TopicsPanel.test; browser: topics inside the centre block, BLOQUEANTE conflict)
- ✓ AC-9 debug footer timeline bars (visuals.test, TimelineBars.test, DebugPanel.test; browser: orange only for llm.call)
- ✓ AC-10 header and identity (visuals.test initials, Header.test; browser V1, V9)
- ✓ AC-11 error states and 403 view (ErrorBanner.test incl. 2 new; browser: network, 60 s timeout via fake clock, 403 view with copiar and no retry)
- ✓ AC-12 accessibility (App.test, StatusChip.test; browser: 3 px blue focus ring on every tab stop, polite live region, reduced motion, fonts blocked gives fallback)
- ✓ AC-13 behaviour unchanged (RF-11 tests only appended; nothing under api/ mcp-server/ db/ compose .github; bundle.test, no-raw-html.test; browser V9)
- ✓ AC-14 nine frames plus extras at 1440 and 1024 (re-captured by the verifier)
Closed 2026-12-09 by the owner (typed in chat: "marque o RF-13 como success com base no CI"): every check of the PR #38 CI is green (`stack` 4m08 with tests/foundation/test_db_schema.py and the stack smoke, `web`, `secrets`, CodeQL and the three analyses; no open code-scanning alert), so the test_db_schema failure the implementer saw was environmental. Plan step 14 is done in f29a4ae: the 3 prototype files are in docs/design/manager-workspace/ with a README of origin and sha256; support.js is byte exact, the two .dc.html files were transcribed by the agent and checked structurally only (caveat in the README). Still open for the owner, not blocking: review of the new interface copy (kicker, callouts, R1 to R5 descriptors, "copiar") and an optional byte comparison of the two .dc.html files. Gates: security approved by the owner's typed line (hash 64f5125e), adr approved by rule. Details: docs/features/RF-13-manager-workspace-redesign/evaluation.md

### RF-12. Evals
Last run: 2026-12-08, commit aa04f0b (verify-feature, cycle 2)
- ✓ AC-1 dataset loads and validates, held-out hash (test_eval_dataset.py, 10 passed)
- ✓ AC-2 graders 1 and 2 (test_eval_graders.py)
- ✓ AC-3 graders 3, 4 and 5 (test_eval_graders.py)
- ✓ AC-4 metric definitions, splits, null denominators (test_eval_metrics.py)
- ✓ AC-5 hand-off RF-07: real ContextWorker with recorded outputs (test_eval_runner_fake.py)
- ✓ AC-6 recorded defects fail the graders (test_eval_runner_fake.py)
- ✓ AC-7 hand-off RF-06: real RagService over pgvector (test_eval_rag.py, 4 passed)
- ✓ AC-8 flow metrics and deferred list (test_eval_metrics.py, test_eval_report.py)
- ✓ AC-9 reports and baseline rules (test_eval_report.py, test_eval_cli.py)
- ✓ AC-10 real-mode safety: fake half passes; live run within the US$0.25 cap (US$0.0313), no key in reports
- ✓ AC-11 make evals works without a key (test_eval_cli.py)
- ✓ AC-12 ruff and mypy --strict over app, tests, evals; files under 400 lines (test_quality.py, test_eval_cli.py)
- ✓ AC-13 live baseline committed (deepseek/deepseek-v4.1-flash-1017, ctx-analyzer-v1, dataset 1, k 3); live test passed per evidence
Verified: ruff and mypy --strict (app, evals) clean, api/tests 377 passed and 2 skipped (live), ../tests 11 passed, nothing changed under api/app, security gate approved by the owner (hash matched). Live evidence accepted (ran at c885b39; c885b39..HEAD touches only evidence and baseline reports); baseline numbers match baseline.json; security gate hash unchanged. Details: docs/features/RF-12-evals/evaluation.md

### RF-10. Observability adapters
Last run: 2026-12-09, commit 2898064 (verify-feature cycle 4 of 4)
- ✓ AC-1 flags off: identity, nothing imported (test_adapters_factory.py::test_flags_off_return_inputs_and_import_nothing)
- ✓ AC-2 every event type becomes a span, trace id mapping, duration and attributes (test_otel_observer.py)
- ✓ AC-3 error status and run root (test_otel_observer.py)
- ✓ AC-4 generation metadata and pass-through (test_langfuse_llm.py); live check passed on the US host, delivery confirmed by read-back (evidence/live-langfuse.md)
- ✓ AC-5 backend failure never changes the result (test_otel_observer.py, test_langfuse_llm.py)
- ✓ AC-6 no forbidden keys, hashed ids, text only with LOG_PAYLOADS (test_adapters_privacy.py)
- ✓ AC-7 settings validation and secrets out of repr (tests/test_config.py)
- ✓ AC-8 missing package gives ConfigError with hint (test_adapters_factory.py)
- ✓ AC-9 real ContextWorker run reaches OTel under one trace id; wrapped client is used; end to end through build_deps and the real graph (test_adapters_handoff.py, test_adapters_wiring.py)
- ✓ AC-10 env example, docs, ruff and mypy, existing suites (api/tests and ../tests pass, no skips among them)
Verified: ruff and mypy --strict clean, api/tests 541 passed and 4 skipped (live tier; needs MCP_SERVER_URL for the running stack), ../tests 11 passed with the stack smoke test not run (soft-fail: the owner acceptance reached this session only as a relayed message, which does not count; the owner must state it directly or run the smoke). Live evidence on 204e8e1 accepted (only docs changed since); langfuse>=5 pin and docs recommendations resolved; gate hashes match the approval record. Details: docs/features/RF-10-observability-adapters/evaluation.md Closed 2026-12-09 by the owner (typed in chat: "marque o RF-10 como success com base no CI"): the stack smoke ran green in the PR #30 `stack` CI check (3m12s), so the soft-fail is resolved.

### RF-14. Evals sync to Langfuse (optional)
Last run: 2026-12-09, commit 6153952 (verify-feature cycle 1: needs human; details in docs/features/RF-14-evals-langfuse-sync/evaluation.md). Closed 2026-12-09 by the owner (typed in chat: "marque o RF-14 como success com base no CI"): every check of the PR #37 CI is green on ba0c05d (`stack`, `web`, `secrets`, CodeQL and the three analyses), after the CodeQL finding py/clear-text-logging-sensitive-data on the summary line was fixed in 700de6e (the host is no longer printed) and the `security` gate was re-approved by the owner for the new hash 009681f2. The live check (AC-4 and AC-6) was not run and stays `pending`: it is the owner's optional run against Langfuse US with LIVE_APPROVED=1 (test_langfuse_sync_live.py), so those two criteria are proven with fakes only.
- ✓ AC-1 flag off: byte-identical to RF-12, no langfuse import, committed baseline untouched (test_eval_langfuse_cli.py::test_flag_off_identical_to_rf12, ::test_flag_off_never_imports_langfuse, ::test_committed_baseline_untouched)
- ✓ AC-2 package missing: exit 2 before any suite, install hint (::test_flag_on_package_missing_exits_2)
- ✓ AC-3 missing key, bad host or bad flag value: exit 2, names the variable only (::test_flag_on_missing_keys_or_bad_host_exits_2)
- — (live pending) AC-4 items with prefixed ids, same ids on rerun (test_eval_langfuse_sync.py::test_items_cover_all_cases_with_prefixed_ids, ::test_second_sync_reuses_same_ids, ::test_items_synced_even_with_split_filter pass with fakes; test_langfuse_sync_live.py::test_live_sync_to_langfuse not run)
- ✓ AC-5 held-out flagged (test_eval_langfuse_sync.py::test_heldout_cases_flagged)
- — (live pending) AC-6 run name and metadata, recorded marking, aborted has no run (::test_run_name_and_metadata, ::test_fake_mode_marked_recorded, ::test_aborted_report_has_no_run pass with fakes; live test not run)
- ✓ AC-7 case and run scores, null omitted (::test_analyzer_case_scores, ::test_rag_case_scores_skip_null, ::test_run_level_scores_from_metrics)
- ✓ AC-8 no secrets or model text sent (::test_payload_has_no_secrets_or_model_text)
- ✓ AC-9 backend failure keeps exit code and reports, flush bounded (test_eval_langfuse_cli.py::test_backend_failure_keeps_exit_code_and_reports, test_eval_langfuse_sync.py::test_flush_is_bounded)
- ✓ Hand-off RF-12 report to client (test_eval_langfuse_cli.py::test_handoff_rf12_report_reaches_fake_client; RAG run not exercised, no database)

### RF-15. Manager Workspace prototype fidelity
Last run: 2026-12-09, commit efa8aeb (verify-feature cycle 1: needs human; details in docs/features/RF-15-manager-workspace-prototype-fidelity/evaluation.md). Harness re-run independently: 2265 pass, 72 allowed, 0 fail. Open: `Header.test.tsx::rejects an invalid free manager id` (also fails on main e22d76e) and `HumanReviewPanel.test.tsx::registers a decision locally` time out at 5 s on this host under load; all 129 tests pass with a 30 s timeout. Closed 2026-12-09 by the owner (typed in chat: "marque o RF-15 como success com base no CI"): every check of the PR #42 CI is green on d8e57e8 (`stack`, `web` with the default 5 s test timeout, `secrets`, CodeQL and the three analyses), so the two timeouts of the dev host did not reproduce in CI and AC-3 and AC-6 are now ✓. The first CI run failed in the `stack` Docker build (the web build context has no `scripts/`, so tsc could not resolve `compare-lib.mjs` from two fidelity tests); fixed in d8e57e8 by excluding those two tests from tsc in web/tsconfig.json (they still run in vitest), with the security hash unchanged.
- ✓ AC-1 harness exists, baseline stored (fidelity-map and fidelity-compare tests; V1, V2 re-run)
- ✓ AC-2 frame and grid (V3, rows F)
- ✓ AC-3 header (rows H pass; Header.test.tsx passes in the PR #42 CI; the 5 s timeout seen on the dev host is pre-existing on main)
- ✓ AC-4 section labels (V3, F-06)
- ✓ AC-5 conversation (ConversationPanel.test.tsx; rows C)
- ✓ AC-6 human review (rows R pass; HumanReviewPanel.test.tsx passes in the PR #42 CI; the dev-host timeout was load-related)
- ✓ AC-7 readiness (visuals, StatusChip, RuleDonut, ReadinessPanel tests; rows D)
- ✓ AC-8 pending items and topics (labels, TopicsPanel tests)
- ✓ AC-9 facts, hypotheses, conflict (EvidencePanel and labels tests; V5)
- ✓ AC-10 scenarios (ScenariosPanel, CapacityBar, labels tests; rows S)
- ✓ AC-11 debug footer (DebugPanel.test.tsx; rows G)
- ✓ AC-12 403 screen (ErrorBanner tests; row X-01)
- ✓ AC-13 error banner, skeletons, spinner (rows X; frames erro, timeout, carregando)
- ✓ AC-14 raw codes (labels tests; raw-code scan clean)
- ✓ AC-15 deliberate differences (tokens tests; global checks; allow-list reasons)
- ✓ AC-16 regression and scope (build passes; scope and no-dependency checks; no third-party request)

### RF-16. Langfuse step-level tracing (optional)
Last run: 2026-12-09, commit 07d1777 (verify-feature cycle 2: needs human, waiting for the owner to close the stack-dependent soft-fail on the green CI; details in docs/features/RF-16-langfuse-step-tracing/evaluation.md). Closed 2026-12-09 by the owner (typed in chat: "marque o RF-16 como success com base no CI"): every check of the PR #43 CI is green on 07d1777 (`stack`, `web`, `secrets`, CodeQL and the three analyses), which covers the stack-dependent tests the verifier could not run (the verifier did not read the `stack` job logs). The live check (AC-12) was run on 2026-12-09, at the owner's request and from the owner's api container environment, against Langfuse US, with the evidence in evidence/live-trace.md.
- ✓ AC-1 flag off: nothing imported or built, factories return their input, events identical (test_langfuse_trace_observer.py::test_flag_off_builds_nothing_and_imports_nothing, test_adapters_factory.py::test_flag_off_returns_inputs_unchanged, test_run_events.py::test_events_identical_with_trace_turns_on_and_off)
- ✓ AC-2 one trace per turn with ids, session and tags (test_langfuse_trace_observer.py::test_one_trace_per_turn_with_ids_session_and_tags, test_turn_trace.py::test_root_input_and_output_summaries)
- ✓ AC-3 tree, parents, durations, retries folded, rules and scenarios (test_turn_trace.py)
- ✓ AC-4 generation under the Analyzer, no loose generation (test_turn_trace.py::test_generation_nested_under_analyzer_per_attempt, test_langfuse_trace_observer.py::test_recorder_sink_makes_no_sdk_call)
- ✓ AC-5 payloads off: no text, amounts or forbidden keys, ids pseudonymized (test_langfuse_trace_privacy.py)
- ✓ AC-6 payloads on: sanitized text, no chunk text, no key (test_langfuse_trace_privacy.py)
- ✓ AC-7 failed turn still traced with ERROR and code, error propagates (test_turn_trace.py, test_langfuse_trace_observer.py::test_node_error_is_traced_and_reraised)
- ✓ AC-8 failing builder or sink never changes the response, one flush thread, no join (test_langfuse_trace_observer.py)
- ✓ AC-9 three scores (test_turn_trace.py)
- ✓ AC-10 concurrent turns do not mix; own events, /debug/runs and RF-14 sync unchanged (test_langfuse_trace_observer.py::test_concurrent_turns_do_not_mix; existing suites green)
- ✓ AC-11 hand-off through the real runner, graph and both workers (test_langfuse_trace_handoff.py)
- ✓ AC-12 trace read back from Langfuse US (evidence/live-trace.md, run 2026-12-09 at the owner's request, model none, cost US$ 0; tree and scores agree with live_trace_check.py)
Verified (verify-feature): ruff and mypy --strict clean; api/tests 561 passed, 6 skipped, 67 errors in 4 runs, plus ../tests 9 passed, 7 skipped; the 67 errors are identical on main 879bdbc (need .env.local and the stack); no intermittent failure reproduced; security (owner line, hash cd836cbe) and adr (rule adr-added) gates approved; cycle 2 (07d1777): weak assertion strengthened, live evidence accepted, same 561/6/67 counts, gate hashes recomputed and matching; open: owner sentence closing the stack-dependent soft-fail on CI.
