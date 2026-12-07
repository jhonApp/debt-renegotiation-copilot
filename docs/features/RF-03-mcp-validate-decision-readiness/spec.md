# RF-03. MCP validate_decision_readiness: Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: medium · Status: Draft · Date: 2026-12-07

## 1. Technical Overview

**What.** The second tool of the Go MCP server: `validate_decision_readiness`. It decides whether there is enough reliable information to start a renegotiation simulation. It authorizes the manager, re-reads the official data (contract, balance age, renegotiation conditions, `journey_supported`) from PostgreSQL, combines it with the conversation-derived facts sent by the caller (objective, monthly capacity, blocking conflicts, conditions version seen), applies the five stable rules R1..R5 and returns one status (`READY`, `NOT_READY`, `ERROR`, `UNSUPPORTED`) with structured blockers. `READY` never means approval or eligibility: only that a simulation may start.

**Why.** The Decision Worker (RF-08) must not decide readiness in Python: official data and rules live in Go and are deterministic and testable (ADR-002, ADR-008, docs/security.md T9). The blockers feed Investigation Topics (ADR-005): `ASK_CUSTOMER` blockers become template questions, `REFRESH_SYSTEM` and `HUMAN_REVIEW` are passed on untouched. This feature reuses the server skeleton, authorization, error and logging conventions created by RF-02.

**Scope.**

**Included:**
- Tool `validate_decision_readiness`: input validation, authorization, readiness service, result and error mapping, `tool.request`/`tool.response` events with rule ids.
- Rules R1..R5, blocker types `MISSING_FIELD`, `STALE_DATA`, `CONTRADICTION`, `UNKNOWN`, resolutions `ASK_CUSTOMER`, `REFRESH_SYSTEM`, `HUMAN_REVIEW`.
- Status precedence `UNSUPPORTED > ERROR > NOT_READY > READY`; all rules are evaluated and all blockers returned.
- Configuration `BALANCE_MAX_AGE_HOURS` (default 24) read by the Go server.
- Consumes (input contract from RF-01): tables `customers` (`journey_supported`), `contracts` (`status`, `balance_as_of`), `renegotiation_conditions` (`conditions_version`, `valid_from`), `manager_customer_links`, role `mcp_ro`. From RF-02: `authz`, `obs`, `apperror`, `mcptools` skeleton.
- Provides (output contract, consumer RF-08 step A): the response in Section 5 (`status`, `blockers[]`, `rules[]`, `resolved_contract_id`, `context_version`, `errors[]`); `resolved_contract_id` and `conditions_version` are what RF-08 sends to `simulate_renegotiation` (RF-04).
- Cross-cutting: authorization (ADR-008, T3) and observability correlation (ADR-011, §13.4) reused from RF-02.

**Excluded:** `simulate_renegotiation` and the calculator (RF-04), the Python MCP client, tool allowlist and routing (RF-05, RF-08), Investigation Topics and `TOPIC_CATALOG` (RF-08), session persistence and `context_version` locking (RF-05), extracting objective, capacity and conflicts from the conversation (RF-07), optional readiness items (history and reason for the financial difficulty), any write, any LLM.

**Requirements / Business Rules.**
- Read-only: connects as `mcp_ro`, no write path.
- Authorization first (ADR-008): no link, or unknown customer, returns `NOT_AUTHORIZED`; a `contract_id` that does not belong to the customer also returns `NOT_AUTHORIZED`.
- Hybrid input: conversation facts come from the caller; official data never does. The server ignores any caller claim about balance age, contract status or journey support.
- Money is `int64` cents (ADR-007): `monthly_capacity_cents` is a JSON integer > 0; ages are integer seconds; no floats.
- Rules (stable ids, never reused):

| Rule | Checks | Blocker when it fails |
|---|---|---|
| R1 | Contract identified. `contract_id` given: must belong to the customer. Absent and the customer has exactly one contract: resolved automatically (`resolved_contract_id`). Absent and 2+ contracts: blocker. A `SETTLED` contract: blocker (inferred). | `MISSING_FIELD` / `ASK_CUSTOMER`, field `contract_id`; settled: `UNKNOWN` / `HUMAN_REVIEW` |
| R2 | Age of `balance_as_of` of the resolved contract is not above `BALANCE_MAX_AGE_HOURS` × 3600 seconds (age exactly at the limit passes; a future `balance_as_of` counts as age 0). Skipped when R1 failed. | `STALE_DATA` / `REFRESH_SYSTEM`, field `balance` |
| R3 | Conditions consulted: `conditions_version` sent equals the current version in the database. Absent: blocker. Different: blocker. | absent: `MISSING_FIELD` / `REFRESH_SYSTEM`; different: `STALE_DATA` / `REFRESH_SYSTEM`; field `conditions_version` |
| R4 | Objective present (`REDUCE_INSTALLMENT` or `PAY_OFF_FASTER`) and `objective_confirmed` true. | `MISSING_FIELD` / `ASK_CUSTOMER`, field `renegotiation_objective`, `detail` `MISSING` or `UNCONFIRMED` |
| R5 | `monthly_capacity_cents` present and `capacity_confirmed` true. | `MISSING_FIELD` / `ASK_CUSTOMER`, field `monthly_payment_capacity`, `detail` `MISSING` or `UNCONFIRMED` |

- Blocking conflicts: each entry of `conflicts[]` with `blocking=true` becomes a `CONTRADICTION` / `ASK_CUSTOMER` blocker with the same `field`; `rule_id` is derived from a fixed map (`declared_monthly_income`, `monthly_payment_capacity` → R5; `renegotiation_objective` → R4; `contract_id` → R1), and an unknown field becomes `UNKNOWN` / `HUMAN_REVIEW` with `rule_id` null (inferred). Entries with `blocking=false` are ignored.
- Status precedence: `UNSUPPORTED` when `customers.journey_supported` is false (no blockers; every rule reported `SKIPPED`); else `ERROR` when official data makes the check impossible (no renegotiation condition valid now, or the resolved contract disappeared between queries); else `NOT_READY` when any blocker exists; else `READY`.
- Blockers are ordered by rule id (R1..R5), then by field, so the output is deterministic.
- "Current conditions version": the `conditions_version` of the row with the latest `valid_from <= now()`; ties broken by the greater `conditions_version` (inferred).
- Logs never contain amounts, the capacity value, names or payloads; they carry rule ids, per-rule result, status and blocker codes.

**Requirements / UX Flows.** No UI. Caller flow (RF-08 step A): call the tool with the ids, `context_version` and the conversation facts → on success read `status` and `blockers[]` → on `isError` read `error_code`. The manager sees the outcome only through Investigation Topics (RF-08/RF-11).

**Error Handling.**

| Case | Detection | Response | Logged |
|---|---|---|---|
| Missing/invalid argument (ids, enum, capacity ≤ 0, over-long fields, more than 20 conflicts) | Validation before any DB call | `INVALID_ARGS` naming the field, no echo of the value | `tool.response` status=error, `error_code=INVALID_ARGS` |
| Manager not linked / customer unknown / contract of another customer | `IsLinked` false, or contract not in the customer's list | `NOT_AUTHORIZED` | authorization decision `deny` |
| No renegotiation condition valid now | Empty conditions query | Normal result with `status=ERROR` and `errors[]` `NO_ACTIVE_CONDITIONS` | status ok, `readiness_status=ERROR` |
| DB timeout or failure | Context deadline (`DB_TIMEOUT_S`) or driver error | `isError` `INTERNAL`, generic message | status=error, `error_code=INTERNAL` |
| Handler panic | Recover in the handler | `INTERNAL` | status=error |

No retries inside the server; the caller owns retries (RF-05).

## 2. Architecture Impact

**Affected components:** `mcp-server/internal/readiness/` (new), `mcp-server/internal/mcptools/validate_decision_readiness.go` (new), `mcp-server/internal/mcptools/server.go`, `mcp-server/internal/repository/postgres.go`, `mcp-server/internal/config/config.go`, `mcp-server/cmd/server/main.go` (modified).

```mermaid
flowchart LR
    Py["Python MCP client (RF-05, RF-08)"] -->|"MCP Streamable HTTP /mcp"| Tool["mcptools.ValidateDecisionReadiness"]
    Tool --> Val["argument validation"]
    Tool --> Authz["authz.Check (RF-02)"]
    Tool --> Svc["readiness.Service"]
    Svc --> Rules["readiness.Evaluate (R1..R5, precedence)"]
    Svc --> Repo["repository.Postgres.ReadinessFacts (pgx, role mcp_ro)"]
    Authz --> Repo
    Repo --> DB[("PostgreSQL")]
    Tool --> Obs["obs: tool.request / tool.response with rule ids"]
```

**Patterns followed.**
- Handler → service → repository with the interface next to the consumer: `mcp-server/internal/mcptools/get_customer_context.go` (`ContextService`), docs/adr/ADR-009.
- Low-level `Server.AddTool`, our own input validation returning `INVALID_ARGS`, `ErrorResult` with `{error_code,message,trace_id}`: `mcp-server/internal/mcptools/get_customer_context.go`, `result.go`.
- Injectable clock (`Deps.Now`) and fake repositories in unit tests: `mcp-server/internal/customer/service_test.go`.
- Config from env with validation: `mcp-server/internal/config/config.go`.
- slog JSON events with common fields and forbidden content keys: `mcp-server/internal/obs/obs.go`.
- Table-driven tests, golden JSON, `integration` build tag with role `mcp_ro`: `mcp-server/internal/mcptools/testdata/context_cus001.golden.json`, `mcp-server/internal/repository/postgres_integration_test.go`.

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Input contract | Hybrid: conversation facts from the caller, official data re-read from PostgreSQL (owner) | Whole `ValidatedContextState` from Python; everything from the database | Go never trusts caller claims about balance age, contract or conditions (T9); the caller must send `conditions_version` |
| R1 contract | Optional `contract_id`; auto-resolve a single contract; 2+ → blocker (owner) | Always required; never received | Happy path works without an extra turn; RF-08 forwards `resolved_contract_id` to the simulation |
| R4/R5 | Missing and unconfirmed are both `MISSING_FIELD`/`ASK_CUSTOMER`, `detail` tells which (owner) | Unconfirmed as `CONTRADICTION`; confirmation only in Python | Fits the `TOPIC_CATALOG` keyed by field (ADR-005); needs two booleans in the input |
| R3 | Compare the `conditions_version` the caller saw with the current one (owner) | Conditions merely exist; boolean flag from Python | Catches a condition change before the simulation; RF-04 still returns `STALE_CONTEXT` for races |
| Aggregation | Evaluate all rules, return all blockers, fixed precedence (owner) | Stop at first blocker; infrastructure failures as `ERROR` | One round trip gives the full gap list; infrastructure failures stay `isError INTERNAL` as in RF-02 |
| Wiring | `NewServer(d Deps, readiness ...*ReadinessDeps)` registers the second tool only when given (inferred) | Always register both | RF-02's `TestServer_ListsOnlyGetCustomerContext` keeps passing unchanged |
| Staleness limit | Seconds: `BALANCE_MAX_AGE_HOURS` × 3600, `age > limit` is stale (inferred) | Float hours | No floats (ADR-007 spirit); boundary is testable |
| Aggregation of facts | New `ReadinessFacts` repository query, separate from `LoadContext` (inferred) | Reuse `LoadContext` | Smaller read; the two tools evolve independently |

**Assumptions.**
- (inferred) The tool arguments `objective`, `objective_confirmed`, `monthly_capacity_cents`, `capacity_confirmed`, `conditions_version`, `conflicts`, `context_version` and the output field names are proposed here; RF-08 adopts them.
- (inferred) `SETTLED` contract → `UNKNOWN`/`HUMAN_REVIEW`; unknown conflict field → `UNKNOWN`/`HUMAN_REVIEW` with `rule_id` null.
- (inferred) `conflicts` limited to 20 entries; `field` and `conditions_version` match `[A-Za-z0-9_.-]{1,64}`.
- (inferred) `context_version` is an integer ≥ 0 echoed back; Go does not verify it (RF-05 owns the lock, ADR-003).
- (inferred) The seed has one contract per customer, so multi-contract and no-condition cases are proven with fake repositories; the database is read-only for `mcp_ro`.
- (inferred) Acceptance criteria AC-1..AC-12 are derived from PRD §4 (RF-03), §7 scenarios 1–5 and 7, HLD, docs/security.md T9 and the original specification §7.A and §8; docs/PRD.md has no numbered Section 9.
- Optional readiness items (history, reason) are out of scope (YAGNI): they have no rule id and block nothing.
- Traceability: PRD §4 RF-03 and §7 → Sections 1 and 7; ADR-002/008 → authorization and single server; ADR-005 → blocker and resolution vocabulary; ADR-007 → money rules; security T9 → R2/R3; observability §Events → logging; owner answers → Section 3 table.
- Candidate ADR: none; the decisions follow existing ADRs.

## 4. Component Overview

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `mcp-server/internal/readiness/types.go` | New | Domain types | `Facts` (official data), `Conversation` (caller facts), `Blocker`, `RuleResult`, `Result`, status/type/resolution constants |
| `mcp-server/internal/readiness/rules.go` | New | Pure rules | `Evaluate(facts, conversation, now, maxAge)` applying R1..R5, conflict mapping, precedence, deterministic ordering |
| `mcp-server/internal/readiness/service.go` | New | Use case | Load facts through a repository interface, call `Evaluate`, map "no conditions" to `ERROR` |
| `mcp-server/internal/repository/postgres.go` | Modified | Data access | Add `ReadinessFacts(ctx, customerID)` (SELECT only, read-only transaction) |
| `mcp-server/internal/config/config.go` | Modified | Configuration | Read and validate `BALANCE_MAX_AGE_HOURS` (positive integer, default 24) |
| `mcp-server/internal/mcptools/validate_decision_readiness.go` | New | MCP handler | Input struct and schema, validation, authz, service call, result/error mapping, events with rule ids |
| `mcp-server/internal/mcptools/server.go` | Modified | Wiring | Register the second tool when readiness deps are provided |
| `mcp-server/cmd/server/main.go` | Modified | Composition root | Build the readiness service and pass it to `NewServer` |
| `mcp-server/internal/readiness/rules_test.go` | New | Unit tests | Rule table, boundaries, precedence, ordering |
| `mcp-server/internal/readiness/service_test.go` | New | Unit tests | Service with a fake repository, no-condition `ERROR`, unsupported |
| `mcp-server/internal/config/config_test.go` | Modified | Unit tests | `BALANCE_MAX_AGE_HOURS` parsing (additive) |
| `mcp-server/internal/mcptools/validate_decision_readiness_test.go` | New | Handler/contract tests | In-memory MCP client, golden files, errors, logs, tool listing |
| `mcp-server/internal/mcptools/testdata/readiness_ready_cus001.golden.json` | New | Contract fixture | Expected `READY` JSON |
| `mcp-server/internal/mcptools/testdata/readiness_notready_cus002.golden.json` | New | Contract fixture | Expected `NOT_READY` JSON with the capacity blocker |
| `mcp-server/internal/repository/postgres_integration_test.go` | Modified | Integration tests | Real Postgres, build tag `integration`, seed facts (additive) |
| `mcp-server/internal/mcptools/validate_decision_readiness_integration_test.go` | New | Integration tests | Seed scenarios through the tool, build tag `integration` |

## 5. API Contracts

MCP endpoint: `POST /mcp` (Streamable HTTP) on `MCP_PORT`; tool `validate_decision_readiness`. `/healthz` unchanged.

**Input**

| Field | Type | Validation |
|---|---|---|
| `customer_id`, `manager_id`, `session_id`, `trace_id` | string | required, 1–64, `[A-Za-z0-9_-]` |
| `context_version` | integer | required, ≥ 0 |
| `contract_id` | string | optional, same pattern |
| `conditions_version` | string | optional, `[A-Za-z0-9_.-]{1,64}` |
| `objective` | string | optional, `REDUCE_INSTALLMENT` or `PAY_OFF_FASTER` |
| `objective_confirmed` | boolean | optional, default false |
| `monthly_capacity_cents` | integer | optional, > 0, ≤ 9007199254740991 |
| `capacity_confirmed` | boolean | optional, default false |
| `conflicts` | array | optional, ≤ 20 items `{ "field": string, "blocking": boolean }` |

```json
{
  "customer_id": "cus-001", "manager_id": "mgr-001", "session_id": "5b1c6f6e-0c1e-4a3a-9a52-2f2b1a9a0001",
  "trace_id": "tr-demo-0001", "context_version": 3,
  "conditions_version": "v1",
  "objective": "REDUCE_INSTALLMENT", "objective_confirmed": true,
  "monthly_capacity_cents": 120000, "capacity_confirmed": true,
  "conflicts": []
}
```

**Success output** (`isError=false`):

```json
{
  "schema_version": "1",
  "status": "READY",
  "context_version": 3,
  "resolved_contract_id": "ctr-001",
  "rules": [
    { "rule_id": "R1", "result": "PASS" }, { "rule_id": "R2", "result": "PASS" },
    { "rule_id": "R3", "result": "PASS" }, { "rule_id": "R4", "result": "PASS" },
    { "rule_id": "R5", "result": "PASS" }
  ],
  "blockers": [],
  "errors": []
}
```

`NOT_READY` example (cus-002, capacity missing):

```json
{
  "schema_version": "1",
  "status": "NOT_READY",
  "context_version": 3,
  "resolved_contract_id": "ctr-002",
  "rules": [
    { "rule_id": "R1", "result": "PASS" }, { "rule_id": "R2", "result": "PASS" },
    { "rule_id": "R3", "result": "PASS" }, { "rule_id": "R4", "result": "PASS" },
    { "rule_id": "R5", "result": "BLOCK" }
  ],
  "blockers": [
    { "rule_id": "R5", "field": "monthly_payment_capacity", "type": "MISSING_FIELD",
      "resolution": "ASK_CUSTOMER", "detail": "MISSING" }
  ],
  "errors": []
}
```

Enums: `status` ∈ `READY | NOT_READY | ERROR | UNSUPPORTED`; `rules[].result` ∈ `PASS | BLOCK | SKIPPED`; `blockers[].type` ∈ `MISSING_FIELD | STALE_DATA | CONTRADICTION | UNKNOWN`; `blockers[].resolution` ∈ `ASK_CUSTOMER | REFRESH_SYSTEM | HUMAN_REVIEW`; `blockers[].rule_id` is `R1..R5` or null; `errors[]` items `{ "rule_id": "R3", "code": "NO_ACTIVE_CONDITIONS", "message": "..." }`. `resolved_contract_id` is null when R1 fails or the status is `UNSUPPORTED`.

**Error output** (`isError=true`, same body as RF-02):

```json
{ "error_code": "NOT_AUTHORIZED", "message": "manager is not authorized for this customer", "trace_id": "tr-demo-0001" }
```

Error codes here: `NOT_AUTHORIZED`, `INVALID_ARGS`, `INTERNAL`. `NOT_FOUND` and `STALE_CONTEXT` are not returned by this tool.

## 6. Data Model

No migration. RF-03 reads the RF-01 schema through the `mcp_ro` role, in one read-only transaction:

| Query | Tables | Notes |
|---|---|---|
| Link check | `manager_customer_links` | RF-02's `IsLinked` |
| Customer flag | `customers` | `journey_supported` by primary key |
| Contracts | `contracts` | `contract_id`, `status`, `balance_as_of` by `customer_id` (index `contracts_customer_id_idx`), ordered by `contract_id` |
| Current conditions | `renegotiation_conditions` | `valid_from <= now()`, newest `valid_from`, its `conditions_version`; zero rows means no active condition |

All queries are parameterized. No money column is read: capacity arrives as input and is never logged or stored.

## 7. Testing Strategy

Acceptance criteria are derived (inferred); all are proven `fake` (fake repository or real Postgres, no LLM involved). Go tests run in a `golang:1.25` container via `make test-go` (RF-02 convention); integration tests use the session database and the seed (cus-001..005, `mgr-001`, `mgr-002`).

| # | Criterion | Tests | Proof |
|---|---|---|---|
| AC-1 | Happy path: confirmed objective and capacity, current conditions version, fresh balance, supported journey → `READY`, all rules `PASS`, `resolved_contract_id` set | `internal/mcptools/validate_decision_readiness_test.go::TestValidateReadiness_Cus001_Ready` (golden); `internal/readiness/service_test.go::TestService_Validate_HappyPath`; `internal/mcptools/validate_decision_readiness_integration_test.go::TestIntegration_Readiness_Cus001Ready` | fake |
| AC-2 | Missing or unconfirmed objective or capacity → `NOT_READY` with `MISSING_FIELD`/`ASK_CUSTOMER` (R4, R5), `detail` `MISSING` or `UNCONFIRMED` | `internal/readiness/rules_test.go::TestR4_R5_ObjectiveAndCapacity`; `internal/mcptools/validate_decision_readiness_test.go::TestValidateReadiness_Cus002_MissingCapacity` (golden); `validate_decision_readiness_integration_test.go::TestIntegration_Readiness_Cus002MissingCapacity` | fake |
| AC-3 | A blocking conflict becomes `CONTRADICTION`/`ASK_CUSTOMER` for the mapped rule; non-blocking conflicts are ignored; unknown field is `UNKNOWN`/`HUMAN_REVIEW` | `internal/readiness/rules_test.go::TestConflicts_BlockingBecomesContradiction`; `validate_decision_readiness_integration_test.go::TestIntegration_Readiness_Cus003IncomeConflict` | fake |
| AC-4 | Stale balance (age above `BALANCE_MAX_AGE_HOURS`) → `STALE_DATA`/`REFRESH_SYSTEM` (R2); age exactly at the limit passes; ages are integer seconds | `internal/readiness/rules_test.go::TestR2_BalanceAgeBoundary`; `internal/readiness/service_test.go::TestService_Validate_StaleBalance`; `internal/repository/postgres_integration_test.go::TestIntegration_ReadinessFacts_Cus004Stale`; `validate_decision_readiness_integration_test.go::TestIntegration_Readiness_Cus004StaleBalance` | fake |
| AC-5 | Unsupported journey (cus-005) → `UNSUPPORTED`, no blockers, all rules `SKIPPED` | `internal/readiness/service_test.go::TestService_Validate_Unsupported`; `validate_decision_readiness_integration_test.go::TestIntegration_Readiness_Cus005Unsupported` | fake |
| AC-6 | Unlinked manager (`mgr-002`), unknown customer, or a `contract_id` of another customer → `NOT_AUTHORIZED` and no readiness data | `validate_decision_readiness_test.go::TestValidateReadiness_NotLinked_ReturnsNotAuthorized`, `::TestValidateReadiness_UnknownCustomer_ReturnsNotAuthorized`, `::TestValidateReadiness_ContractOfAnotherCustomer_ReturnsNotAuthorized`; `validate_decision_readiness_integration_test.go::TestIntegration_Readiness_Mgr002Denied` | fake |
| AC-7 | Missing, empty, over-long or malformed arguments (ids, enum, capacity ≤ 0, over 20 conflicts) → `INVALID_ARGS` before any DB call | `validate_decision_readiness_test.go::TestValidateReadiness_InvalidArgs` (table over each field) | fake |
| AC-8 | R3: absent `conditions_version` → `MISSING_FIELD`/`REFRESH_SYSTEM`; different version → `STALE_DATA`/`REFRESH_SYSTEM`; no active condition → status `ERROR` with `NO_ACTIVE_CONDITIONS` | `internal/readiness/rules_test.go::TestR3_ConditionsVersion`; `internal/readiness/service_test.go::TestService_Validate_NoActiveConditions_ReturnsError` | fake |
| AC-9 | R1: valid `contract_id` passes; single contract resolves automatically; 2+ contracts without `contract_id` → `MISSING_FIELD`/`ASK_CUSTOMER`; `SETTLED` → `UNKNOWN`/`HUMAN_REVIEW`; R2 is `SKIPPED` when R1 fails | `internal/readiness/rules_test.go::TestR1_ContractResolution` | fake |
| AC-10 | All blockers are returned (no stop at the first), ordered by rule id then field; status precedence `UNSUPPORTED > ERROR > NOT_READY > READY`; same input gives identical output | `internal/readiness/rules_test.go::TestEvaluate_AggregatesAllBlockers`, `::TestEvaluate_StatusPrecedence`, `::TestEvaluate_Deterministic` | fake |
| AC-11 | `tool.request` and `tool.response` carry the same `trace_id`, the rule ids with results, status and blocker codes; logs contain no capacity value, names, amounts or payload; a DB failure returns `INTERNAL` | `validate_decision_readiness_test.go::TestValidateReadinessLogs_ShareTraceIDAndOmitContent`, `::TestValidateReadiness_DBFailure_ReturnsInternal` | fake |
| AC-12 | `tools/list` exposes `validate_decision_readiness` next to `get_customer_context` when readiness is wired, and RF-02's server without it still exposes only `get_customer_context`; the config reads `BALANCE_MAX_AGE_HOURS` and rejects invalid values; the pool still cannot write | `validate_decision_readiness_test.go::TestServer_ListsBothTools`; `internal/mcptools/get_customer_context_test.go::TestServer_ListsOnlyGetCustomerContext` (unchanged); `internal/config/config_test.go::TestLoad_BalanceMaxAge`; `internal/repository/postgres_integration_test.go::TestIntegration_PoolCannotWrite` (RF-02, unchanged) | fake |

**Live check:** not applicable. No criterion depends on a model provider or an agent.

**Verification script:** not applicable. No criterion depends on the DOM.

**Hand-off tests.** RF-03 consumes only the RF-01 schema and the RF-02 skeleton (provided by code in the same server and by tables; covered by the integration tests above, which run the real RF-02 `authz` and `obs` with the seed). It is the provider of the readiness result: the consumer's hand-off test belongs to RF-08 (`Decision Worker` calls the tool, routes on `status`, and passes `REFRESH_SYSTEM`/`HUMAN_REVIEW` through), implemented after this feature. The demo scenarios of PRD §7 are verified end to end in RF-09.

**Test data and fixtures.** A fixed clock (`Deps.Now`) for deterministic ages; fake repositories for multi-contract, settled-contract and no-condition cases (the seed has one contract per customer and `mcp_ro` cannot write); two golden JSON files; the RF-01 seed for integration tests; session database from `.env.local`. Seed freshness: cus-001..003 and cus-005 use `now()` at seed time, so run `make seed` before the integration suite (RF-02 convention).

**Not tested here:** the Python client, retries and routing (RF-05, RF-08), Investigation Topics (RF-08), `simulate_renegotiation` (RF-04), optimistic lock on `context_version` (RF-05), behaviour under concurrent load.
