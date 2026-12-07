# RF-02. MCP get_customer_context: Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: medium · Status: Draft · Date: 2026-12-07

## 1. Technical Overview

**What.** The first tool of the Go MCP server: `get_customer_context`. Given `customer_id`, `manager_id`, `session_id` and `trace_id`, it checks that the manager is linked to the customer, then returns the customer profile, all of the customer's contracts with their debts, and the current renegotiation conditions. Every block carries `as_of`, `source` and an age computed by the server. It also turns the RF-01 stub into the real MCP server: Streamable HTTP endpoint at `/mcp`, structured logs with `trace_id`, domain error codes.

**Why.** Context Intelligence step 2 (Structured Retrieval) needs official, dated data from a single place (ADR-002), and authorization must be enforced again in Go (ADR-008, T3 in docs/security.md). RF-03 and RF-04 reuse the server skeleton, the authorization package and the error/logging conventions created here, which is why RF-02 merges first in wave 1.

**Scope.**

**Included:**
- MCP server skeleton: config from env, `slog` JSON logging, `/mcp` (Streamable HTTP) and `/healthz` on the same port, graceful shutdown.
- Tool `get_customer_context` and its input validation.
- Authorization manager↔customer from `manager_customer_links`.
- Domain error convention: `CallToolResult` with `isError=true` and a JSON body `{"error_code","message","trace_id"}`; codes `NOT_AUTHORIZED`, `NOT_FOUND`, `INVALID_ARGS`, plus `INTERNAL` for unexpected failures (inferred; `STALE_CONTEXT` is defined for RF-04).
- Events `tool.request` and `tool.response` (docs/observability.md) with the same `trace_id`.
- Provides (output contract, consumers RF-07 step 2, RF-03 and RF-04 reuse the skeleton): the response in Section 5. Fields: `customer`, `contracts[].debts[]`, `conditions`, each with `as_of`/`source`/`*_age_seconds`.
- Consumes (input contract, from RF-01): tables `customers`, `contracts`, `debts`, `renegotiation_conditions`, `manager_customer_links` and role `mcp_ro`.
- Cross-cutting: authorization (ADR-008) and observability correlation (ADR-011, §13.4) implemented here as shared building blocks.

**Excluded:** `validate_decision_readiness` (RF-03), `simulate_renegotiation` and the calculator (RF-04), the Python MCP client and tool allowlist (RF-05), any decision about staleness (the tool only reports age; R2 lives in RF-03), RAG, any write.

**Requirements / Business Rules.**
- Read-only. The server connects with the `mcp_ro` role; there is no write path.
- Money is `int64` cents, serialized as JSON integers (ADR-007); no floats anywhere in the payload, including ages (`*_age_seconds` is an integer).
- `customer_id`, `manager_id`, `session_id`, `trace_id`: required, 1–64 characters, `[A-Za-z0-9_-]` (inferred).
- Authorization first: no link → `NOT_AUTHORIZED`, also when the customer does not exist, so existence is not leaked. `NOT_FOUND` is returned only after authorization if the customer disappears between the two queries (inferred).
- Returns all contracts of the customer (no `contract_id` argument); the conversation may not have identified the contract yet.
- The tool never decides whether data is stale; it reports `*_age_seconds`, computed as `retrieved_at - as_of` using the server clock.
- Conditions are institutional (not per customer): all rows with `valid_from <= now()`, ordered by `term_months`.
- Logs never contain names, amounts, or payloads (docs/observability.md privacy rules).

**Requirements / UX Flows.** No UI. Caller flow (RF-07): call the tool with the four arguments → on success parse `structuredContent`/JSON text → on `isError` read `error_code`.

**Error Handling.**

| Case | Detection | Response | Logged |
|---|---|---|---|
| Missing/invalid argument | Validation before any DB call | `INVALID_ARGS` naming the field, no echo of the value | `tool.response` status=error, `error_code=INVALID_ARGS` |
| Manager not linked / customer unknown | `IsLinked` false | `NOT_AUTHORIZED` | authorization decision `deny` |
| Customer missing after authorization | Empty profile query | `NOT_FOUND` | status=error |
| DB timeout or failure | Context deadline (`DB_TIMEOUT_S`) or driver error | `INTERNAL`, generic message | status=error, `error_code=INTERNAL` |
| Server panic in handler | Recover middleware | `INTERNAL` | status=error |

No retries inside the server; the caller owns retries (RF-05).

## 2. Architecture Impact

**Affected components:** `mcp-server/cmd/server/main.go` (modified), `mcp-server/internal/{config,obs,apperror,authz,customer,repository,mcptools}` (new), `mcp-server/go.mod` (modified), `mcp-server/Dockerfile` (modified), `Makefile` (modified).

```mermaid
flowchart LR
    Py["Python MCP client (RF-05/RF-07)"] -->|"MCP Streamable HTTP /mcp"| Tool["mcptools.GetCustomerContext"]
    Tool --> Val["argument validation"]
    Tool --> Authz["authz.Check"]
    Tool --> Svc["customer.Service"]
    Authz --> Repo["repository.Postgres (pgx, role mcp_ro)"]
    Svc --> Repo
    Repo --> DB[("PostgreSQL")]
    Tool --> Obs["obs: tool.request / tool.response (slog JSON, trace_id)"]
```

**Patterns followed.**
- `slog` JSON with `component=go` and `error_code`, env-only config: `mcp-server/cmd/server/main.go` (RF-01).
- Layering handler → service → repository, interface defined next to the consumer: docs/adr/ADR-009.
- Integer-cent money: docs/adr/ADR-007; table definitions in `db/migrations/002_domain_tables.sql`.
- Table-driven tests: docs/guidelines.md (Go).

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Error transport | `isError=true` result with JSON `{error_code,message,trace_id}` (owner) | JSON-RPC errors; always-success with status | Python reads `error_code` without protocol exceptions; error shape is our own contract |
| Payload scope | All contracts + debts + conditions, with ages (owner) | One contract by `contract_id`; no conditions | Larger payload; no extra round trips; R3 can see conditions were consulted |
| Staleness | Report `*_age_seconds`, never judge | Server flags `stale: true` | RF-03 stays the only owner of R2; ages as integer seconds instead of hours to avoid floats (small deviation from the owner's wording "age_hours") |
| MCP SDK | `github.com/modelcontextprotocol/go-sdk`, Streamable HTTP handler (inferred) | `mark3labs/mcp-go` | Official SDK as the case requires; exact API checked at implementation |
| DB driver | `pgx/v5` pool (inferred) | `database/sql` + lib/pq | Better context/timeouts; one more dependency |
| Auth miss | Same `NOT_AUTHORIZED` for unlinked and unknown customer | Distinct codes | No existence leak |
| Test location | Go tests run in a `golang:1.23` container (`make test-go`) | Require local Go | Works on this machine without Go installed |

**Assumptions.**
- (inferred) New dependencies need owner approval through the `dependencies` gate at implementation.
- (inferred) Package names and the `INTERNAL` code; Python (RF-05) adds `INTERNAL` to its error enum.
- (inferred) DB access uses `DATABASE_URL`, `DB_TIMEOUT_S` (default 5) and `MCP_INTERNAL_PORT` (default 8081) already defined in RF-01.
- (inferred) `retrieved_at` is the server clock in UTC, RFC 3339.
- (inferred) Acceptance criteria AC-1..AC-8 are derived from PRD §4 (RF-02), §8 of the HLD and docs/security.md; docs/PRD.md has no numbered Section 9.
- Traceability: PRD §4 RF-02 and HLD §5 → Sections 1, 4, 5; ADR-007 → money rules; ADR-008 and security T3 → authorization; observability §Events and Correlation → logging; owner answers → error transport and payload.

## 4. Component Overview

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `mcp-server/cmd/server/main.go` | Modified | Composition root | Load config, build pool, wire service and tool, serve `/mcp` and `/healthz`, graceful shutdown |
| `mcp-server/internal/config/config.go` | New | Configuration | Read env (`DATABASE_URL`, `MCP_INTERNAL_PORT`, `DB_TIMEOUT_S`), validate, defaults |
| `mcp-server/internal/obs/obs.go` | New | Logging | slog JSON logger, helper that stamps common fields (`ts`, `trace_id`, `session_id`, `manager_id`, `customer_id`, `component=go`, `event`, `status`, `duration_ms`, `error_code`) |
| `mcp-server/internal/apperror/apperror.go` | New | Error codes | Typed errors, code constants, conversion to the `isError` result body |
| `mcp-server/internal/authz/authz.go` | New | Authorization | `Check(manager, customer)` using a `LinkChecker` interface; returns allow/deny decision for logs |
| `mcp-server/internal/customer/types.go` | New | Domain types | Profile, Contract, Debt, Condition, Context (cents `int64`, `time.Time`) |
| `mcp-server/internal/customer/service.go` | New | Use case | Load context, compute ages from a clock interface, assemble the response model |
| `mcp-server/internal/repository/postgres.go` | New | Data access | `IsLinked`, `LoadContext` (SELECT only) with timeouts |
| `mcp-server/internal/mcptools/get_customer_context.go` | New | MCP handler | Input struct, validation, authz, service call, result/error mapping, request/response events |
| `mcp-server/internal/mcptools/server.go` | New | MCP server wiring | Create the SDK server, register the tool, build the HTTP handler |
| `mcp-server/go.mod`, `mcp-server/go.sum` | Modified/New | Dependencies | Add the MCP SDK and pgx |
| `mcp-server/Dockerfile` | Modified | Build | Copy `internal/` and `go.sum` |
| `Makefile` | Modified | Tests | Target `test-go` running `go test ./...` (and integration tests) in a `golang:1.23` container |
| `mcp-server/internal/authz/authz_test.go` | New | Unit tests | Allow/deny table |
| `mcp-server/internal/customer/service_test.go` | New | Unit tests | Ages, ordering, assembly with a fake repository |
| `mcp-server/internal/mcptools/get_customer_context_test.go` | New | Handler/contract tests | In-memory MCP client, golden file, errors, logs, tool listing |
| `mcp-server/internal/mcptools/testdata/context_cus001.golden.json` | New | Contract fixture | Expected JSON for cus-001 with a fixed clock |
| `mcp-server/internal/repository/postgres_integration_test.go` | New | Integration tests | Real Postgres, build tag `integration` |

## 5. API Contracts

MCP endpoint: `POST /mcp` (Streamable HTTP, MCP protocol) on `MCP_PORT`; tool `get_customer_context`. `/healthz` is unchanged.

**Input**

| Field | Type | Validation |
|---|---|---|
| `customer_id` | string | required, 1–64, `[A-Za-z0-9_-]` |
| `manager_id` | string | same |
| `session_id` | string | same |
| `trace_id` | string | same |

```json
{ "customer_id": "cus-001", "manager_id": "mgr-001", "session_id": "5b1c6f6e-0c1e-4a3a-9a52-2f2b1a9a0001", "trace_id": "tr-demo-0001" }
```

**Success output** (JSON in the result content; `isError=false`):

```json
{
  "schema_version": "1",
  "retrieved_at": "2026-12-07T12:00:00Z",
  "customer": {
    "customer_id": "cus-001", "name": "Ana Exemplo Souza", "segment": "varejo",
    "declared_monthly_income_cents": 500000,
    "income_as_of": "2026-12-07T11:00:00Z", "income_age_seconds": 3600,
    "journey_supported": true, "source": "cadastro-ficticio"
  },
  "contracts": [
    {
      "contract_id": "ctr-001", "product": "Emprestimo pessoal", "status": "DELINQUENT",
      "balance_cents": 1800000, "balance_as_of": "2026-12-07T11:00:00Z",
      "balance_age_seconds": 3600, "source": "core-banking-ficticio",
      "debts": [
        { "debt_id": "dbt-001", "amount_cents": 1800000, "days_overdue": 45,
          "as_of": "2026-12-07T11:00:00Z", "age_seconds": 3600 }
      ]
    }
  ],
  "conditions": {
    "conditions_version": "v1",
    "items": [
      { "condition_id": "cond-A", "label": "Cenario A - 12 meses", "term_months": 12,
        "charges_cents": 180000, "valid_from": "2026-01-01T00:00:00Z", "source": "politica-ficticia" },
      { "condition_id": "cond-B", "label": "Cenario B - 24 meses", "term_months": 24,
        "charges_cents": 540000, "valid_from": "2026-01-01T00:00:00Z", "source": "politica-ficticia" }
    ]
  }
}
```

**Error output** (`isError=true`; no echo of caller-supplied values):

```json
{ "error_code": "NOT_AUTHORIZED", "message": "manager is not authorized for this customer", "trace_id": "tr-demo-0001" }
```

Error codes here: `NOT_AUTHORIZED`, `NOT_FOUND`, `INVALID_ARGS`, `INTERNAL`.

## 6. Data Model

No migration. RF-02 reads the RF-01 schema through the `mcp_ro` role:

| Query | Tables | Notes |
|---|---|---|
| Link check | `manager_customer_links` | `SELECT 1 WHERE manager_id=$1 AND customer_id=$2` |
| Profile | `customers` | by primary key |
| Contracts | `contracts` | by `customer_id` (index `contracts_customer_id_idx`), ordered by `contract_id` |
| Debts | `debts` | by `contract_id = ANY($1)` (index `debts_contract_id_idx`), ordered by `debt_id` |
| Conditions | `renegotiation_conditions` | `valid_from <= now()` ordered by `term_months` |

All queries are parameterized; no string-built SQL. Money columns are `BIGINT` and map to `int64`.

## 7. Testing Strategy

Acceptance criteria are derived (inferred); all are proven `fake` (fake repository or real Postgres, no LLM involved). Go tests run in a `golang:1.23` container via `make test-go`; integration tests use the session database and the seed.

| # | Criterion | Tests | Proof |
|---|---|---|---|
| AC-1 | A linked manager receives profile, all contracts with debts, and conditions, each with `as_of` and `source` | `internal/mcptools/get_customer_context_test.go::TestGetCustomerContext_Authorized_ReturnsFullContext`; `internal/customer/service_test.go::TestService_GetContext_AssemblesContext`; `internal/repository/postgres_integration_test.go::TestIntegration_LoadContext_Cus001` | fake |
| AC-2 | An unlinked manager (or unknown customer) receives `NOT_AUTHORIZED` and no data | `internal/authz/authz_test.go::TestCheck`; `internal/mcptools/get_customer_context_test.go::TestGetCustomerContext_NotLinked_ReturnsNotAuthorized`, `::TestGetCustomerContext_UnknownCustomer_ReturnsNotAuthorized`; `postgres_integration_test.go::TestIntegration_IsLinked_Mgr002Denied` | fake |
| AC-3 | Missing, empty, over-long or malformed arguments return `INVALID_ARGS` before any DB call | `get_customer_context_test.go::TestGetCustomerContext_InvalidArgs` (table over each field) | fake |
| AC-4 | Old data (cus-004) is returned with the correct age and no error | `service_test.go::TestService_GetContext_StaleDataReportsAgeWithoutError`; `postgres_integration_test.go::TestIntegration_StaleCustomerCus004` | fake |
| AC-5 | Money values are integer cents in the JSON; ages are integers; no decimal point in numbers | `get_customer_context_test.go::TestGetCustomerContext_MoneyIsIntegerCents` (compares with `testdata/context_cus001.golden.json`) | fake |
| AC-6 | `tool.request` and `tool.response` carry the same `trace_id`; logs contain no names, amounts or payload | `get_customer_context_test.go::TestToolLogs_ShareTraceIDAndOmitContent`; `internal/obs/obs_test.go::TestLogger_CommonFields` | fake |
| AC-7 | The server cannot write: the pool role has no write privileges | `postgres_integration_test.go::TestIntegration_PoolCannotWrite` | fake |
| AC-8 | `tools/list` exposes exactly `get_customer_context` | `get_customer_context_test.go::TestServer_ListsOnlyGetCustomerContext` | fake |

Also: `get_customer_context_test.go::TestErrorResult_Shape` (isError true, JSON keys `error_code`, `message`, `trace_id`) and `::TestGetCustomerContext_DBFailure_ReturnsInternal`.

**Live check:** not applicable. No criterion depends on a model provider or an agent.

**Verification script:** not applicable. No criterion depends on the DOM.

**Hand-off tests.** RF-02 consumes only RF-01's schema (provided by tables, covered by the integration tests above). It is the provider of the context payload: covered by the hand-off test of RF-07 (Structured Retrieval) and by the readiness/simulation tests of RF-03/RF-04, implemented after this feature. The cross-feature check that the `trace_id` sent by Python appears in Go logs is split: the Go side is `TestToolLogs_ShareTraceIDAndOmitContent` (here); the Python side belongs to RF-05/RF-09.

**Test data and fixtures.** A fixed `Clock` for deterministic ages; the golden file; the RF-01 seed (cus-001..005, `mgr-001`, `mgr-002`) for integration tests; session database from `.env.local`.

**Not tested here:** the Python client, retries and timeouts of the caller (RF-05), readiness and simulation tools (RF-03, RF-04), behaviour under concurrent load.
