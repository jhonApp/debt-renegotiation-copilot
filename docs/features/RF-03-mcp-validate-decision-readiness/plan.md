# RF-03. MCP validate_decision_readiness: Implementation Plan

Spec: docs/features/RF-03-mcp-validate-decision-readiness/spec.md · Complexity: medium · Phases: 3

## Prerequisites

- RF-01 and RF-02 are `success` and merged into `main` (schema, seed, `mcp_ro`, Go skeleton, `authz`, `obs`, `apperror`, `mcptools`). No Foundation features pending.
- No new third-party module is expected (the MCP SDK and pgx come from RF-02), so the `dependencies` gate should not fire; if `go.mod` changes, the `gate-approver` escalates it. No migration, so the `schema` gate does not fire. The `security` gate fires only if a path it covers changes (authorization logic is reused, not changed).
- Go builds and tests run in a `golang:1.25` container (`make test-go`) against this session's database from `.env.local`, with its own ports and a session database (see the global environment rules). Run `make seed` before the integration suite so the fresh-balance customers have current `as_of`.
- No LLM key and no live check are needed.
- Commit convention: English messages, one commit per phase, feature branch `feat/RF-03-mcp-validate-decision-readiness`, pull request into `main` with CI green (docs/adr/ADR-013-ci-cd-github-actions.md).

## Phase 1: Configuration and the pure rules

Goal: the readiness rules R1..R5, the status precedence and the staleness limit exist as pure, fully tested Go code with no database.

Covers: RF-03; AC-3, AC-4, AC-8, AC-9, AC-10 (rule part) and the config part of AC-12.

1. **Configuration** - Read and validate `BALANCE_MAX_AGE_HOURS` (positive integer, default 24) next to the existing settings, and expose it as a duration for the rules (spec Section 1, Business Rules; Section 4).
2. **Readiness domain types** - Define the official-data facts, the conversation facts sent by the caller, the blocker, the per-rule result and the readiness result, with the status, blocker-type and resolution vocabularies (spec Sections 1 and 5).
3. **Rules engine** - Implement `Evaluate` for R1..R5, the conflict-to-rule mapping, the status precedence and the deterministic ordering, using an injected clock and limit (spec Section 1, Business Rules).
4. **Rules tests** - Table-driven tests covering each rule, the age boundary in seconds, conflicts, aggregation of all blockers, precedence and determinism (spec Section 7, AC-3, AC-4, AC-8, AC-9, AC-10).

Done when: `internal/readiness/rules_test.go::TestR1_ContractResolution`, `::TestR2_BalanceAgeBoundary`, `::TestR3_ConditionsVersion`, `::TestR4_R5_ObjectiveAndCapacity`, `::TestConflicts_BlockingBecomesContradiction`, `::TestEvaluate_AggregatesAllBlockers`, `::TestEvaluate_StatusPrecedence`, `::TestEvaluate_Deterministic` and `internal/config/config_test.go::TestLoad_BalanceMaxAge` pass.

## Phase 2: Data access and the readiness service

Goal: given a customer, the service loads the official facts from PostgreSQL read-only and returns a readiness result, including the `ERROR` case for missing conditions.

Covers: RF-03; AC-1, AC-4, AC-5, AC-8 (service part).

5. **Repository** - Add the read-only facts query of spec Section 6 (journey flag, contracts with status and balance date, current conditions version) to the existing Postgres repository, inside the read-only transaction and the call timeout.
6. **Readiness service** - Compose the repository facts with the caller's conversation facts, call the rules engine, and turn "no active condition" into the `ERROR` status with its error entry, leaving infrastructure failures as internal errors.
7. **Service and integration tests** - Unit tests with a fake repository for the happy path, stale balance, unsupported journey and no active conditions, plus integration tests that read the seed facts of cus-001, cus-004 and cus-005 (spec Section 7).

Done when: `internal/readiness/service_test.go::TestService_Validate_HappyPath`, `::TestService_Validate_StaleBalance`, `::TestService_Validate_Unsupported`, `::TestService_Validate_NoActiveConditions_ReturnsError` and the integration tests `internal/repository/postgres_integration_test.go::TestIntegration_ReadinessFacts_Cus001`, `::TestIntegration_ReadinessFacts_Cus004Stale`, `::TestIntegration_ReadinessFacts_Cus005Unsupported` pass.

## Phase 3: MCP tool, wiring and end-to-end contract

Goal: an MCP client can list both tools and call `validate_decision_readiness` over HTTP, receiving the contract of spec Section 5 or a structured error, for every seed scenario.

Covers: RF-03; AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-11, AC-12.

8. **Tool handler** - Implement `validate_decision_readiness`: argument validation, authorization first (including a contract that belongs to another customer), the service call, result and error mapping, and the `tool.request`/`tool.response` events with rule ids and no sensitive content (spec Sections 1 and 5).
9. **MCP server wiring** - Register the second tool next to the first without changing the first tool's server constructor behaviour, and compose the readiness service in the main entry point (spec Section 3, Wiring).
10. **Contract fixtures** - Add the golden JSON for the `READY` and `NOT_READY` results and the handler tests through an in-memory MCP client (errors, logs, tool listing, database failure).
11. **Seed scenario and compose check** - Run the tool against the seed for cus-001 to cus-005 and `mgr-002` through integration tests, then against the compose stack with a real MCP call, confirming no write is possible and the logs carry rule ids without amounts.

Done when: `internal/mcptools/validate_decision_readiness_test.go::TestValidateReadiness_Cus001_Ready`, `::TestValidateReadiness_Cus002_MissingCapacity`, `::TestValidateReadiness_NotLinked_ReturnsNotAuthorized`, `::TestValidateReadiness_UnknownCustomer_ReturnsNotAuthorized`, `::TestValidateReadiness_ContractOfAnotherCustomer_ReturnsNotAuthorized`, `::TestValidateReadiness_InvalidArgs`, `::TestValidateReadiness_DBFailure_ReturnsInternal`, `::TestValidateReadinessLogs_ShareTraceIDAndOmitContent`, `::TestServer_ListsBothTools`, `internal/mcptools/get_customer_context_test.go::TestServer_ListsOnlyGetCustomerContext` (unchanged) and the integration tests `internal/mcptools/validate_decision_readiness_integration_test.go::TestIntegration_Readiness_Cus001Ready`, `::TestIntegration_Readiness_Cus002MissingCapacity`, `::TestIntegration_Readiness_Cus003IncomeConflict`, `::TestIntegration_Readiness_Cus004StaleBalance`, `::TestIntegration_Readiness_Cus005Unsupported`, `::TestIntegration_Readiness_Mgr002Denied` pass. Live check: not applicable.
