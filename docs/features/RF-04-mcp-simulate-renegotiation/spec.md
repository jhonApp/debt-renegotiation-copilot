# RF-04. MCP simulate_renegotiation: Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: medium · Status: Draft · Date: 2026-12-07

## 1. Technical Overview

**What.** The third tool of the Go MCP server: `simulate_renegotiation`. Given a contract, the conditions version the caller saw, and the monthly capacity the customer declared, it authorizes the manager, reloads the official data (contract, balance, supported journey, current renegotiation conditions) from PostgreSQL, revalidates what the calculation needs, and computes one scenario per current condition with integer cents. It returns `SUCCESS`, `NO_SCENARIOS`, `STALE_CONTEXT` or `ERROR`. It never approves, contracts or moves money: a scenario is a comparison, not an offer.

**Why.** The Decision Worker (RF-08) must not calculate in Python: money rules, rounding and staleness live in Go and are deterministic and testable (ADR-002, ADR-007, docs/security.md T9). The tool is called only after readiness is `READY` (RF-03), but it revalidates the minimum it depends on, so a stale or unsupported case cannot produce a number even if the caller skips readiness. This feature defines the remainder rule that ADR-007 left to it.

**Scope.**

**Included:**
- Tool `simulate_renegotiation`: input validation, authorization, simulation service, financial calculator, result and error mapping, `tool.request`/`tool.response` events.
- Financial calculator on `int64` cents: `total = balance + charges`, `installment = ceil(total / term)`, `fits_capacity = installment <= capacity`, with overflow checks.
- Minimal own revalidation (spec Section 1, Business Rules) and the statuses `SUCCESS`, `NO_SCENARIOS`, `STALE_CONTEXT`, `ERROR`.
- A generic tool registrar so the server composes RF-02, RF-03 and RF-04 tools (spec Section 3).
- Consumes (input contract from RF-01): tables `customers` (`journey_supported`), `contracts` (`status`, `balance_cents`, `balance_as_of`), `renegotiation_conditions`, `manager_customer_links`, role `mcp_ro`. From RF-02: `authz`, `obs`, `apperror` (`STALE_CONTEXT` already defined), the `mcptools` skeleton. From RF-03 (merged before this feature is implemented): `BALANCE_MAX_AGE_HOURS` in `config`, `NewServer` wiring.
- Provides (output contract, consumer RF-08 step C): the response in Section 5 (`status`, `scenarios[]`, `conditions_version`, `errors[]`, `context_version`), validated by Python before reaching the Response Builder.
- Cross-cutting: authorization (ADR-008, T3), money as integer cents (ADR-007), observability correlation (ADR-011).

**Excluded:** `validate_decision_readiness` and its rules (RF-03), the Python request builder and response validation (RF-08), choosing or ranking scenarios, excluding scenarios by capacity (DP-01 keeps `fits_capacity` as an indicator only), interest or rate calculation (the conditions carry fixed `charges_cents`), the UI disclaimer (RF-11), session persistence (RF-05), any write, any LLM.

**Requirements / Business Rules.**
- Read-only: connects as `mcp_ro`; no write path.
- Authorization first (ADR-008): no link, unknown customer, or a `contract_id` that is not the customer's returns `NOT_AUTHORIZED`.
- Money is `int64` cents (ADR-007): inputs and outputs are JSON integers; no floats; every sum is overflow-checked.
- Calculation per condition: `total_cents = balance_cents + charges_cents`; `installment_cents = ceil(total_cents / term_months)` (remainder rounds the installment up, never down); `fits_capacity = installment_cents <= monthly_capacity_cents`. `total_cents` stays `balance + charges`, so the installments may add up to at most `term_months - 1` cents more than `total_cents`. Reference: balance `1800000`, capacity `120000` gives A (12 months, charges `180000`): total `1980000`, installment `165000`, does not fit; B (24 months, charges `540000`): total `2340000`, installment `97500`, fits.
- Scenarios are the conditions of the current version (the newest `valid_from <= now()`, ties by greater `conditions_version`) with `valid_from <= now()`, ordered by `term_months`. No scenario is excluded because it does not fit the capacity.
- Revalidation (own subset, no dependency on the RF-03 package): contract not `SETTLED`; customer `journey_supported`; balance age not above `BALANCE_MAX_AGE_HOURS` × 3600 seconds (a future date counts as age 0). Any failure is status `ERROR`.
- Staleness of conditions: `conditions_version` sent differs from the current version → status `STALE_CONTEXT`, no scenarios, the current version returned.
- Precedence: `ERROR` (revalidation) > `STALE_CONTEXT` > `NO_SCENARIOS` (no condition valid now, or `balance_cents == 0`) > `SUCCESS`.
- `objective` is validated (`REDUCE_INSTALLMENT` or `PAY_OFF_FASTER`) and echoed in the output; it does not change the calculation (inferred).
- Logs carry the status, the scenario count, `fits_capacity` per scenario and `conditions_version`; never balances, charges, installments or the capacity.

**Requirements / UX Flows.** No UI. Caller flow (RF-08 step C): build the request from the `ValidatedContextState` and the `resolved_contract_id` and `conditions_version` of RF-03 → call the tool → on success validate `schema`, `status` and `context_version` → on `isError` read `error_code`. The conversation history is never sent.

**Error Handling.**

| Case | Detection | Response | Logged |
|---|---|---|---|
| Missing/invalid argument (ids, enum, capacity ≤ 0, `context_version` < 0) | Validation before any DB call | `INVALID_ARGS` naming the field, no echo of the value | `tool.response` status=error, `error_code=INVALID_ARGS` |
| Manager not linked / customer unknown / contract of another customer | `IsLinked` false, or contract not in the customer's rows | `NOT_AUTHORIZED` | authorization decision `deny` |
| Contract settled, journey unsupported, balance older than the limit | Revalidation | Normal result, `status=ERROR`, `errors[]` with `CONTRACT_SETTLED`, `JOURNEY_UNSUPPORTED` or `BALANCE_STALE` | status ok, `simulation_status=ERROR` |
| Conditions version differs | Version comparison | Normal result, `status=STALE_CONTEXT`, `current_conditions_version` | status ok, `simulation_status=STALE_CONTEXT` |
| No condition valid now, or balance zero | Empty conditions query or `balance_cents == 0` | Normal result, `status=NO_SCENARIOS` | status ok |
| Arithmetic overflow | Checked add in the calculator | Normal result, `status=ERROR`, `errors[]` `CALCULATION_OVERFLOW` | status ok |
| DB timeout or failure, handler panic | Context deadline, driver error, recover | `isError` `INTERNAL`, generic message | status=error, `error_code=INTERNAL` |

No retries inside the server; the caller owns retries (RF-05).

## 2. Architecture Impact

**Affected components:** `mcp-server/internal/simulation/` (new), `mcp-server/internal/mcptools/simulate_renegotiation.go` (new), `mcp-server/internal/mcptools/server.go`, `mcp-server/internal/repository/postgres.go`, `mcp-server/cmd/server/main.go` (modified).

```mermaid
flowchart LR
    Py["Python MCP client (RF-05, RF-08)"] -->|"MCP Streamable HTTP /mcp"| Tool["mcptools.SimulateRenegotiation"]
    Tool --> Val["argument validation"]
    Tool --> Authz["authz.Check (RF-02)"]
    Tool --> Svc["simulation.Service"]
    Svc --> Rules["revalidation and status precedence"]
    Svc --> Calc["simulation.Calculate (int64 cents)"]
    Svc --> Repo["repository.Postgres.SimulationFacts (pgx, role mcp_ro)"]
    Authz --> Repo
    Repo --> DB[("PostgreSQL")]
    Tool --> Obs["obs: tool.request / tool.response, no amounts"]
```

**Patterns followed.**
- Handler → service → repository with the interface next to the consumer: `mcp-server/internal/mcptools/get_customer_context.go`, `mcp-server/internal/readiness/service.go`, docs/adr/ADR-009.
- Low-level `Server.AddTool`, own validation returning `INVALID_ARGS`, `ErrorResult` with `{error_code,message,trace_id}`: `mcp-server/internal/mcptools/get_customer_context.go`, `result.go`.
- Pure domain package with an injected clock, fake repositories in unit tests: `mcp-server/internal/readiness/` (RF-03), `mcp-server/internal/customer/service_test.go`.
- Read-only repeatable-read transaction per tool call: `mcp-server/internal/repository/postgres.go`.
- Golden JSON and `integration` build tag: `mcp-server/internal/mcptools/testdata/`, `postgres_integration_test.go`.
- Integer-cent money and its contract tests: docs/adr/ADR-007.

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Revalidation | Own minimal subset: contract not settled, journey supported, balance fresh, conditions version current (owner) | Reuse `readiness.Evaluate` and refuse if not `READY`; no revalidation | RF-04 depends only on RF-01 and RF-02 (PRD graph) but duplicates the age rule; still blocks stale and unsupported cases (T9) |
| Remainder rule | `installment = ceil(total / term)` (owner; ADR-007 delegated it here) | Floor; round half up; distribute the remainder over installments | Never understates the installment; installments may exceed `total` by less than `term` cents |
| Capacity | `fits_capacity` indicator only, no exclusion (DP-01, owner) | Drop scenarios that do not fit | The manager sees every option; RF-11 shows the flag |
| Scenario source | All conditions of the current version valid now, ordered by `term_months` | A fixed pair A/B | Adding a condition in the database adds a scenario with no code change |
| Status model | Domain outcomes are normal results; only authorization, arguments and infrastructure are `isError` | Everything as errors | The caller routes on `status`; same convention as RF-03 |
| Overflow | Checked `int64` arithmetic, `ERROR` on overflow | Ignore (seed values are small) | A few more lines; no silent wrap-around |
| Server composition | `NewServer(d Deps, extra ...Registrar)`; `ReadinessDeps` and `SimulationDeps` implement an unexported-method interface (inferred) | One more variadic parameter per tool | RF-03 callers keep compiling; this modifies the RF-03 wiring |
| Revalidation rules location | Inside `simulation` (inferred) | Shared package with RF-03 | Small duplication of the age comparison; independent features |

**Assumptions.**
- (inferred) Argument names: `contract_id`, `conditions_version` (required), `objective`, `monthly_capacity_cents`, `context_version`; output field names; RF-08 adopts them.
- (inferred) `errors[].code` values `CONTRACT_SETTLED`, `JOURNEY_UNSUPPORTED`, `BALANCE_STALE`, `CALCULATION_OVERFLOW`.
- (inferred) Zero balance yields `NO_SCENARIOS`; no condition valid now also yields `NO_SCENARIOS` (not `STALE_CONTEXT`).
- (inferred) `BALANCE_MAX_AGE_HOURS` is read through `config.Config.BalanceMaxAge`, added by RF-03; implementation starts after RF-03 is merged into `main`.
- (inferred) The seed has one contract per customer, so remainder, zero-balance, overflow, settled and multi-condition cases are proven with a fake repository; the database is read-only for `mcp_ro`.
- (inferred) Acceptance criteria AC-1..AC-11 are derived from PRD §4 (RF-04) and §7, ADR-007, docs/security.md T9 and the original specification §8; docs/PRD.md has no numbered Section 9.
- Traceability: PRD §4 RF-04 → Sections 1, 4, 5; ADR-007 and the owner's answer → calculator and remainder rule; DP-01 → `fits_capacity`; ADR-002/008 and T3 → authorization; T9 → `STALE_CONTEXT`; observability §Events → logging; RF-02 and RF-03 specs → conventions.
- Candidate ADR: none; the remainder rule is the decision ADR-007 explicitly assigned to this spec.

## 4. Component Overview

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `mcp-server/internal/simulation/types.go` | New | Domain types | `Facts`, `Contract`, `Condition`, `Request`, `Scenario`, `Result`, `ErrorEntry`, status and error-code constants, sentinel errors |
| `mcp-server/internal/simulation/calculator.go` | New | Financial calculator | `Calculate(balance, condition, capacity)` with checked add and ceiling division, `fits_capacity` |
| `mcp-server/internal/simulation/service.go` | New | Use case | Load facts, revalidate, compare versions, build scenarios, apply the status precedence |
| `mcp-server/internal/repository/postgres.go` | Modified | Data access | Add `SimulationFacts(ctx, customerID, contractID)` (SELECT only, read-only transaction) |
| `mcp-server/internal/mcptools/simulate_renegotiation.go` | New | MCP handler | Input struct and schema, validation, authz, service call, result/error mapping, events without amounts |
| `mcp-server/internal/mcptools/server.go` | Modified | Wiring | Replace the readiness-only variadic with a `Registrar` list; register all given tools |
| `mcp-server/cmd/server/main.go` | Modified | Composition root | Build the simulation service and pass its deps to `NewServer` |
| `mcp-server/internal/simulation/calculator_test.go` | New | Unit tests | Reference case, remainder rule, overflow, boundaries |
| `mcp-server/internal/simulation/service_test.go` | New | Unit tests | Statuses and precedence with a fake repository |
| `mcp-server/internal/mcptools/simulate_renegotiation_test.go` | New | Handler/contract tests | In-memory MCP client, golden file, errors, logs, tool listing |
| `mcp-server/internal/mcptools/testdata/simulation_success_cus001.golden.json` | New | Contract fixture | Expected `SUCCESS` JSON for the reference case |
| `mcp-server/internal/repository/postgres_integration_test.go` | Modified | Integration tests | Real Postgres, build tag `integration`, seed facts (additive) |
| `mcp-server/internal/mcptools/simulate_renegotiation_integration_test.go` | New | Integration tests | Seed scenarios through the tool, build tag `integration` |

## 5. API Contracts

MCP endpoint: `POST /mcp` (Streamable HTTP) on `MCP_PORT`; tool `simulate_renegotiation`. `/healthz` unchanged.

**Input**

| Field | Type | Validation |
|---|---|---|
| `customer_id`, `manager_id`, `session_id`, `trace_id` | string | required, 1–64, `[A-Za-z0-9_-]` |
| `context_version` | integer | required, ≥ 0 |
| `contract_id` | string | required, same pattern |
| `conditions_version` | string | required, `[A-Za-z0-9_.-]{1,64}` |
| `objective` | string | required, `REDUCE_INSTALLMENT` or `PAY_OFF_FASTER` |
| `monthly_capacity_cents` | integer | required, > 0, ≤ 9007199254740991 |

```json
{
  "customer_id": "cus-001", "manager_id": "mgr-001", "session_id": "5b1c6f6e-0c1e-4a3a-9a52-2f2b1a9a0001",
  "trace_id": "tr-demo-0001", "context_version": 4, "contract_id": "ctr-001", "conditions_version": "v1",
  "objective": "REDUCE_INSTALLMENT", "monthly_capacity_cents": 120000
}
```

**Success output** (`isError=false`):

```json
{
  "schema_version": "1",
  "status": "SUCCESS",
  "context_version": 4,
  "contract_id": "ctr-001",
  "objective": "REDUCE_INSTALLMENT",
  "conditions_version": "v1",
  "current_conditions_version": "v1",
  "balance_cents": 1800000,
  "monthly_capacity_cents": 120000,
  "scenarios": [
    { "condition_id": "cond-A", "label": "Cenario A - 12 meses", "term_months": 12,
      "charges_cents": 180000, "total_cents": 1980000, "installment_cents": 165000, "fits_capacity": false },
    { "condition_id": "cond-B", "label": "Cenario B - 24 meses", "term_months": 24,
      "charges_cents": 540000, "total_cents": 2340000, "installment_cents": 97500, "fits_capacity": true }
  ],
  "errors": []
}
```

`STALE_CONTEXT` example (the caller saw `v0`): same envelope with `"status": "STALE_CONTEXT"`, `"conditions_version": "v0"`, `"current_conditions_version": "v1"`, `"scenarios": []`. `NO_SCENARIOS`: `"scenarios": []` and `current_conditions_version` null when no condition is valid. `ERROR`: `"scenarios": []` and `"errors": [{ "code": "BALANCE_STALE", "message": "..." }]`.

Enums: `status` ∈ `SUCCESS | NO_SCENARIOS | STALE_CONTEXT | ERROR`; `errors[].code` ∈ `CONTRACT_SETTLED | JOURNEY_UNSUPPORTED | BALANCE_STALE | CALCULATION_OVERFLOW`. All money fields and `term_months` are JSON integers.

**Error output** (`isError=true`, same body as RF-02 and RF-03):

```json
{ "error_code": "NOT_AUTHORIZED", "message": "manager is not authorized for this customer", "trace_id": "tr-demo-0001" }
```

Error codes here: `NOT_AUTHORIZED`, `INVALID_ARGS`, `INTERNAL`. `STALE_CONTEXT` is a result status, not an `isError` code, for this tool.

## 6. Data Model

No migration. RF-04 reads the RF-01 schema through the `mcp_ro` role, in one read-only transaction:

| Query | Tables | Notes |
|---|---|---|
| Link check | `manager_customer_links` | RF-02's `IsLinked` |
| Customer flag | `customers` | `journey_supported` by primary key; no row → customer not found |
| Contract | `contracts` | `contract_id`, `status`, `balance_cents`, `balance_as_of` where `contract_id = $1 AND customer_id = $2`; no row → contract not owned |
| Current conditions | `renegotiation_conditions` | newest `valid_from <= now()` gives the current `conditions_version`; then all rows of that version with `valid_from <= now()` ordered by `term_months` |

All queries are parameterized. Money columns are `BIGINT` and map to `int64`.

## 7. Testing Strategy

Acceptance criteria are derived (inferred); all are proven `fake` (fake repository or real Postgres, no LLM involved). Go tests run in a `golang:1.25` container via `make test-go`; integration tests use the session database and the seed (cus-001..005, `mgr-001`, `mgr-002`); run `make seed` first so the fresh balances have a current `as_of`.

| # | Criterion | Tests | Proof |
|---|---|---|---|
| AC-1 | Reference case: balance `1800000`, capacity `120000` gives A (installment `165000`, total `1980000`, does not fit) and B (installment `97500`, total `2340000`, fits), status `SUCCESS` | `internal/simulation/calculator_test.go::TestCalculate_ReferenceCaseAandB`; `internal/mcptools/simulate_renegotiation_test.go::TestSimulateRenegotiation_Cus001_Success` (golden); `simulate_renegotiation_integration_test.go::TestIntegration_Simulation_Cus001Success` | fake |
| AC-2 | The installment rounds up on any remainder; exact divisions are exact; sums are overflow-checked | `calculator_test.go::TestCalculate_InstallmentRoundsUp` (table), `::TestCalculate_OverflowIsError` | fake |
| AC-3 | `fits_capacity` is only an indicator: no scenario is excluded, even when none fits | `internal/simulation/service_test.go::TestService_Simulate_NoScenarioExcludedByCapacity` | fake |
| AC-4 | A different `conditions_version` gives `STALE_CONTEXT`, no scenarios, and the current version | `service_test.go::TestService_Simulate_StaleConditionsVersion`; `simulate_renegotiation_integration_test.go::TestIntegration_Simulation_StaleConditionsVersion` | fake |
| AC-5 | Settled contract, unsupported journey, balance older than the limit, or overflow give status `ERROR` with the matching code and no scenarios; `ERROR` wins over `STALE_CONTEXT` | `service_test.go::TestService_Simulate_ErrorCases` (table), `::TestService_Simulate_StatusPrecedence`; `internal/repository/postgres_integration_test.go::TestIntegration_SimulationFacts_Cus004Stale`; `simulate_renegotiation_integration_test.go::TestIntegration_Simulation_Cus004StaleBalance`, `::TestIntegration_Simulation_Cus005Unsupported` | fake |
| AC-6 | No condition valid now, or a zero balance, gives `NO_SCENARIOS` | `service_test.go::TestService_Simulate_NoScenarios` | fake |
| AC-7 | Unlinked manager (`mgr-002`), unknown customer, or a `contract_id` of another customer returns `NOT_AUTHORIZED` and no simulation data | `simulate_renegotiation_test.go::TestSimulateRenegotiation_NotLinked_ReturnsNotAuthorized`, `::TestSimulateRenegotiation_UnknownCustomer_ReturnsNotAuthorized`, `::TestSimulateRenegotiation_ContractOfAnotherCustomer_ReturnsNotAuthorized`; `postgres_integration_test.go::TestIntegration_SimulationFacts_ForeignContract`; `simulate_renegotiation_integration_test.go::TestIntegration_Simulation_Mgr002Denied` | fake |
| AC-8 | Missing, empty, over-long or malformed arguments return `INVALID_ARGS` before any DB call | `simulate_renegotiation_test.go::TestSimulateRenegotiation_InvalidArgs` (table over each field) | fake |
| AC-9 | `tool.request` and `tool.response` share one `trace_id`; the response event carries status, scenario count, `fits_capacity` per scenario and `conditions_version`; logs contain no balances, charges, installments or capacity; a DB failure returns `INTERNAL` | `simulate_renegotiation_test.go::TestSimulationLogs_ShareTraceIDAndOmitAmounts`, `::TestSimulateRenegotiation_DBFailure_ReturnsInternal` | fake |
| AC-10 | Every money value and `term_months` in the JSON is an integer literal; the response matches the golden file | `simulate_renegotiation_test.go::TestSimulateRenegotiation_MoneyIsIntegerCents` (compares with `testdata/simulation_success_cus001.golden.json`) | fake |
| AC-11 | `tools/list` exposes all three tools when wired; the RF-02 and RF-03 server tests still pass unchanged; the pool still cannot write | `simulate_renegotiation_test.go::TestServer_ListsAllThreeTools`; `internal/mcptools/get_customer_context_test.go::TestServer_ListsOnlyGetCustomerContext` (unchanged); `internal/mcptools/validate_decision_readiness_test.go::TestServer_ListsBothTools` (unchanged); `postgres_integration_test.go::TestIntegration_PoolCannotWrite` (RF-02, unchanged); `::TestIntegration_SimulationFacts_Cus001` | fake |

**Live check:** not applicable. No criterion depends on a model provider or an agent.

**Verification script:** not applicable. No criterion depends on the DOM.

**Hand-off tests.** RF-04 consumes only the RF-01 schema and the RF-02 skeleton (covered by the integration tests above, which run the real `authz` and `obs` with the seed). It is the provider of the simulation result: the consumer's hand-off test belongs to RF-08 (Decision Worker builds the request from the readiness result, calls the tool, validates `status` and `context_version`), implemented after this feature. The demo scenarios of PRD §7 are verified end to end in RF-09.

**Test data and fixtures.** A fixed clock for deterministic ages; fake repositories for remainder, zero-balance, overflow, settled and multi-condition cases (the seed has one contract per customer and `mcp_ro` cannot write); one golden JSON; the RF-01 seed for integration tests; session database from `.env.local`.

**Not tested here:** the Python client, request building and response validation (RF-05, RF-08), readiness rules (RF-03), the UI disclaimer (RF-11), behaviour under concurrent load.
