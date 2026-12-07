# Feature status

Central state of the project. Updated by `spec-writer`, `implement-feature` and `verify-feature`. Read it first when starting a session. A feature is done only when `verify-feature` sets `success`.
Format: see `~/.claude/skills/spec-writer/status-template.md`.

| ID | Feature | Wave | Depends on | Spec | Phases | Criteria | Live | Status | Verified at |
|---|---|---|---|---|---|---|---|---|---|
| RF-01 | Foundation | 0 | none | yes | 3/3 | 7/7 | n/a | success | 2026-12-07 b4cd543 |
| RF-02 | MCP get_customer_context | 1 | RF-01 | yes | 3/3 | 8/8 | n/a | success | 2026-12-07 7a89cb5 |
| RF-03 | MCP validate_decision_readiness | 1 | RF-01, RF-02 | yes | 3/3 | 12/12 | n/a | implemented | 2026-12-07 9c7ab13 |
| RF-04 | MCP simulate_renegotiation | 1 | RF-01, RF-02 | no | none | none | none | not started | none |
| RF-05 | Python core | 1 | RF-01 | no | none | none | none | not started | none |
| RF-06 | RAG | 1 | RF-01 | no | none | none | none | not started | none |
| RF-07 | Context Intelligence Worker | 2 | RF-02, RF-05, RF-06 | no | none | none | none | not started | none |
| RF-08 | Decision Worker | 2 | RF-03, RF-04, RF-05 | no | none | none | none | not started | none |
| RF-09 | API + workflow | 3 | RF-07, RF-08 | no | none | none | none | not started | none |
| RF-10 | Observability adapters (optional) | 5 | RF-05, RF-07 | no | none | none | none | not started | none |
| RF-11 | Manager Workspace | 4 | RF-09 | no | none | none | none | not started | none |
| RF-12 | Evals | 4 | RF-06, RF-07 | no | none | none | none | not started | none |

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
Last run: 2026-12-07, commit 9c7ab13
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
