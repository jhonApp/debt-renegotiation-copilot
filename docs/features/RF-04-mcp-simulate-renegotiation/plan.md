# RF-04. MCP simulate_renegotiation: Implementation Plan

Spec: docs/features/RF-04-mcp-simulate-renegotiation/spec.md · Complexity: medium · Phases: 3

## Prerequisites

- RF-01 and RF-02 are `success` and merged into `main`. **RF-03 must be merged into `main` before implementation starts**: RF-04 modifies the same wiring files (`server.go`, `main.go`, `repository/postgres.go`) and reads `BALANCE_MAX_AGE_HOURS` from the `config` added by RF-03. Merge in wave order (PRD §5).
- No new third-party module is expected (the MCP SDK and pgx come from RF-02), so the `dependencies` gate should not fire; if `go.mod` changes, the `gate-approver` escalates it. No migration, so the `schema` gate does not fire. The `security` gate fires when the new authorization handler is in the diff; the owner approves it by hand.
- Go builds and tests run in a `golang:1.25` container (`make test-go`) against this session's database from `.env.local`, with its own ports and a session database (see the global environment rules). Run `make seed` before the integration suite.
- No LLM key and no live check are needed.
- Commit convention: English messages, one commit per phase, feature branch `feat/RF-04-mcp-simulate-renegotiation`, pull request into `main` with CI green (docs/adr/ADR-013-ci-cd-github-actions.md).

## Phase 1: Domain types and the financial calculator

Goal: the simulation types and the integer-cent calculator exist as pure, fully tested Go code with no database.

Covers: RF-04; AC-1 (calculator part), AC-2.

1. **Simulation domain types** - Define the official facts, the request, the scenario, the result, the status and error-code vocabularies and the sentinel errors (spec Sections 1 and 5).
2. **Financial calculator** - Implement the per-condition calculation with checked addition, ceiling division for the installment and the `fits_capacity` indicator (spec Section 1, Business Rules; ADR-007).
3. **Calculator tests** - Table-driven tests for the reference case, the remainder rule, exact divisions, boundaries and overflow (spec Section 7, AC-1, AC-2).

Done when: `internal/simulation/calculator_test.go::TestCalculate_ReferenceCaseAandB`, `::TestCalculate_InstallmentRoundsUp` and `::TestCalculate_OverflowIsError` pass.

## Phase 2: Data access and the simulation service

Goal: given a customer and a request, the service loads the official facts read-only and returns the right status with its scenarios.

Covers: RF-04; AC-1 to AC-6, AC-11 (repository part).

4. **Repository** - Add the read-only facts query of spec Section 6 (journey flag, the customer's contract, the current conditions of the current version) to the existing Postgres repository, inside the read-only transaction and the call timeout.
5. **Simulation service** - Revalidate contract, journey and balance age, compare the conditions version, build one scenario per current condition with the calculator and apply the status precedence, using an injected clock and the age limit (spec Section 1, Business Rules).
6. **Service and integration tests** - Unit tests with a fake repository for every status and the precedence, plus integration tests that read the seed facts of cus-001, cus-004 and a foreign contract (spec Section 7).

Done when: `internal/simulation/service_test.go::TestService_Simulate_NoScenarioExcludedByCapacity`, `::TestService_Simulate_StaleConditionsVersion`, `::TestService_Simulate_ErrorCases`, `::TestService_Simulate_StatusPrecedence`, `::TestService_Simulate_NoScenarios` and the integration tests `internal/repository/postgres_integration_test.go::TestIntegration_SimulationFacts_Cus001`, `::TestIntegration_SimulationFacts_Cus004Stale`, `::TestIntegration_SimulationFacts_ForeignContract` pass.

## Phase 3: MCP tool, wiring and end-to-end contract

Goal: an MCP client can list the three tools and call `simulate_renegotiation` over HTTP, receiving the contract of spec Section 5 or a structured error, for every seed scenario.

Covers: RF-04; AC-1, AC-4, AC-5, AC-7, AC-8, AC-9, AC-10, AC-11.

7. **Tool handler** - Implement `simulate_renegotiation`: argument validation, authorization first (including a contract that belongs to another customer), the service call, result and error mapping, and the `tool.request`/`tool.response` events without amounts (spec Sections 1 and 5).
8. **MCP server wiring** - Replace the readiness-only registration by a generic tool registrar so RF-02, RF-03 and RF-04 tools compose, keeping the existing server tests unchanged, and compose the simulation service in the main entry point (spec Section 3, Server composition).
9. **Contract fixtures** - Add the golden JSON for the reference case and the handler tests through an in-memory MCP client (errors, logs, integer money, tool listing, database failure).
10. **Seed scenarios** - Run the tool against the seed for cus-001, cus-004, cus-005 and `mgr-002` through integration tests (spec Section 7).
11. **Compose check** - Rebuild the `mcp-server` image, call the three tools over `/mcp` in the compose stack, and confirm no write is possible and the logs carry statuses and `fits_capacity` without amounts.

Done when: `internal/mcptools/simulate_renegotiation_test.go::TestSimulateRenegotiation_Cus001_Success`, `::TestSimulateRenegotiation_NotLinked_ReturnsNotAuthorized`, `::TestSimulateRenegotiation_UnknownCustomer_ReturnsNotAuthorized`, `::TestSimulateRenegotiation_ContractOfAnotherCustomer_ReturnsNotAuthorized`, `::TestSimulateRenegotiation_InvalidArgs`, `::TestSimulateRenegotiation_DBFailure_ReturnsInternal`, `::TestSimulateRenegotiation_MoneyIsIntegerCents`, `::TestSimulationLogs_ShareTraceIDAndOmitAmounts`, `::TestServer_ListsAllThreeTools`, the unchanged `internal/mcptools/get_customer_context_test.go::TestServer_ListsOnlyGetCustomerContext` and `internal/mcptools/validate_decision_readiness_test.go::TestServer_ListsBothTools`, and the integration tests `internal/mcptools/simulate_renegotiation_integration_test.go::TestIntegration_Simulation_Cus001Success`, `::TestIntegration_Simulation_StaleConditionsVersion`, `::TestIntegration_Simulation_Cus004StaleBalance`, `::TestIntegration_Simulation_Cus005Unsupported`, `::TestIntegration_Simulation_Mgr002Denied` pass. Live check: not applicable.
