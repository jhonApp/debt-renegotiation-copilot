# RF-02. MCP get_customer_context: Implementation Plan

Spec: docs/features/RF-02-mcp-get-customer-context/spec.md · Complexity: medium · Phases: 3

## Prerequisites

- RF-01 is `success` (schema, seed, `mcp_ro` role, compose stack, Go stub). No Foundation features pending.
- The `dependencies` gate applies: the MCP Go SDK and pgx are new third-party modules; the `gate-approver` escalates them to the owner, who approves by hand.
- No local Go: Go builds and tests run in a `golang:1.23` container (`make test-go`), against this session's database from `.env.local` and its own ports (see global environment rules).
- No LLM key and no live check are needed.
- Commit convention: English messages, one commit per phase, feature branch (see docs/guidelines.md).

## Phase 1: Server skeleton, configuration, errors and logging

Goal: the server starts with validated config, structured logging and the domain error convention, still answering `/healthz`.

Covers: RF-02; AC-6 (logging part), error shape of AC-2/AC-3.

1. **Config and dependencies** - Add environment-based configuration with defaults and validation, and the new module dependencies (spec Sections 3 and 4).
2. **Observability helper** - Create the JSON logger that stamps the common event fields and never accepts payload content (spec Section 1, Requirements).
3. **Error codes** - Define the typed domain errors and their conversion to the `isError` JSON body (spec Section 5).
4. **Test runner** - Add `make test-go` and update the Dockerfile so the module builds with `internal/` packages.

Done when: `internal/obs/obs_test.go::TestLogger_CommonFields` and `internal/mcptools/get_customer_context_test.go::TestErrorResult_Shape` pass, and `/healthz` still returns 200 in the compose stack.

## Phase 2: Authorization, data access and the tool logic

Goal: given valid arguments, the domain layer authorizes and assembles the full customer context with ages from the real database.

Covers: RF-02; AC-1, AC-2, AC-4, AC-5 (service part), AC-7.

5. **Authorization** - Implement the manager↔customer check behind a link-checker interface, returning an allow/deny decision for logging (spec Section 1, Business Rules).
6. **Repository** - Implement the read-only Postgres queries of spec Section 6 with the call timeout, using the `mcp_ro` connection.
7. **Customer service** - Assemble profile, contracts, debts and conditions into the response model, computing ages from an injectable clock and keeping money as integer cents.

Done when: `authz_test.go::TestCheck`, `service_test.go::TestService_GetContext_AssemblesContext`, `::TestService_GetContext_StaleDataReportsAgeWithoutError`, and the integration tests `TestIntegration_LoadContext_Cus001`, `::TestIntegration_IsLinked_Mgr002Denied`, `::TestIntegration_StaleCustomerCus004`, `::TestIntegration_PoolCannotWrite` pass.

## Phase 3: MCP tool, endpoint and end-to-end contract

Goal: an MCP client can list the tool and call it over HTTP, receiving the contract of spec Section 5 or a structured error.

Covers: RF-02; AC-1, AC-2, AC-3, AC-5, AC-6, AC-8.

8. **Tool handler** - Implement `get_customer_context`: argument validation, authorization first, service call, result and error mapping, and the `tool.request`/`tool.response` events.
9. **MCP server wiring** - Register the single tool in the SDK server, expose it at `/mcp` next to `/healthz`, and compose everything in `main.go` with graceful shutdown.
10. **Contract fixtures and end-to-end check** - Add the golden JSON and run the tool through an in-memory MCP client and then against the compose stack with the seed data (cus-001 success, `mgr-002` denied, cus-004 stale).

Done when: `get_customer_context_test.go::TestGetCustomerContext_Authorized_ReturnsFullContext`, `::TestGetCustomerContext_NotLinked_ReturnsNotAuthorized`, `::TestGetCustomerContext_UnknownCustomer_ReturnsNotAuthorized`, `::TestGetCustomerContext_InvalidArgs`, `::TestGetCustomerContext_MoneyIsIntegerCents`, `::TestToolLogs_ShareTraceIDAndOmitContent`, `::TestGetCustomerContext_DBFailure_ReturnsInternal` and `::TestServer_ListsOnlyGetCustomerContext` pass. Live check: not applicable.
