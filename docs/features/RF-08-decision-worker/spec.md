# RF-08. Decision Worker: Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: medium · Status: Draft · Date: 2026-12-07

## 1. Technical Overview

**What.** The deterministic second worker of the workflow (HLD §4, ADR-001): steps A to F as plain Python functions in a new package `api/app/decision/`. Given the session record that Context Intelligence (RF-07) just saved, it asks the Go server whether the case is ready (`validate_decision_readiness`, RF-03), routes on the status, builds Investigation Topics from a static catalog (ADR-005) or asks for a simulation (`simulate_renegotiation`, RF-04), builds and validates the `DecisionResponse`, and persists the decision. It has no LLM, no RAG, no HTTP route and no LangGraph wiring.

**Why.** Readiness, money and staleness are decided by Go and are deterministic (ADR-002, ADR-006, docs/security.md T7 and T9). Python must only translate the validated state into tool requests, route on a closed set of statuses, and refuse to return anything inconsistent: a simulation without readiness, a topic that hides a blocker, a response that does not match the saved version (docs/guidelines.md, "Response validation"). Keeping the steps as functions makes each rule testable with exact expectations (docs/evaluation.md, deterministic part).

**Scope.**

**Included:**
- Step A: build `ReadinessRequest` from `ValidatedContextState` and call `validate_decision_readiness` through the RF-05 client with role `DECISION`.
- Conditional routing on `ReadinessStatus` with an exhaustive `match/case` (HLD §4 table).
- Step B: `TOPIC_CATALOG` and `build_topics` (ADR-005): `ASK_CUSTOMER` blockers become deduplicated topics; `REFRESH_SYSTEM` and `HUMAN_REVIEW` blockers are preserved untouched in `pending_blockers`; unknown blockers become `HUMAN_REVIEW`.
- Step C: build `SimulationRequest` from the validated state and the readiness result (`resolved_contract_id`, `conditions_version`), call `simulate_renegotiation`, validate the answer against what was sent.
- Step D and E: Response Builder and Response Validation for `DecisionResponse` (contract, version and status/content consistency).
- Step F: persist the decision with `SessionRepository.save_decision`, before returning.
- Controlled failure: any MCP failure or invalid response becomes a valid `DecisionResponse` with readiness `ERROR` and no simulation, never a stack trace.
- Observability: the events `readiness.result`, `routing.decision`, `investigation.result`, `simulation.result`, `response.validation` (docs/observability.md), plus the existing `persist.decision` and `mcp.call`.
- Consumes (input contracts): from RF-05 `ValidatedContextState`, `SessionRecord`, `SessionRepository.save_decision`, `McpClient` with `CallContext(role=DECISION)`, `Observer`; from RF-03 `ReadinessResult` (`status`, `blockers[]`, `resolved_contract_id`, `context_version`); from RF-04 `SimulationResult` (`status`, `scenarios[]`, `conditions_version`, `context_version`); from RF-07 the facts listed in Section 6.
- Provides (output contracts, consumers RF-09 and RF-11): `DecisionWorker.run(...) -> DecisionResponse` (Section 5), the saved `sessions.decision` JSONB, and the five events above.
- Cross-cutting: authorization (ADR-008: every Go call carries `manager_id`; a `NOT_AUTHORIZED` answer becomes a controlled failure) and observability correlation (one `trace_id` on every event).

**Excluded:** the LangGraph node and graph, FastAPI routes, `X-Manager-Id` and the 403 before retrieval (RF-09); Context Intelligence, facts extraction and the `conditions_version` and `contract_id` facts themselves (RF-07); the UI and the "valores fictícios" notice (RF-11); evals (RF-12); `get_customer_context` (not in the `DECISION` allowlist); an LLM Question Phraser (DP-05); automatic refresh of `REFRESH_SYSTEM` blockers in the same run (DP-03); excluding scenarios by capacity (DP-01); any Go change, migration or new dependency; any write other than `sessions.decision`.

**Requirements / Business Rules.**
- The worker never reads the conversation text. Every tool argument comes from `ValidatedContextState`; `manager_id`, `session_id` and `trace_id` come from `CallContext` (RF-05 injects them).
- Readiness is decided only by Go. Python never turns `NOT_READY` into `READY`, never edits a blocker's type, and never calls `simulate_renegotiation` unless readiness is `READY` (docs/security.md T7, T8, T9).
- Routing table (HLD §4):

  | Readiness | Route | Result |
  |---|---|---|
  | `READY` | `SIMULATE` | simulation call; response carries `simulation` |
  | `NOT_READY` | `INVESTIGATE` | topics and `pending_blockers`; no simulation |
  | `ERROR` | `CONTROLLED_FAILURE` | no topics, no simulation, `errors[]` filled from the readiness errors |
  | `UNSUPPORTED` | `HUMAN_REFERRAL` | no topics, no simulation, one `ResponseError` with code `HUMAN_REFERRAL` |

  A status outside the enum raises `AssertionError` from the `default` branch (guidelines: exhaustive default that raises).
- Blocker handling (ADR-005): resolution `ASK_CUSTOMER` → a topic; `REFRESH_SYSTEM` and `HUMAN_REVIEW` → `pending_blockers` unchanged (the next run calls readiness again, which is how a refreshed balance is picked up; DP-03). An `ASK_CUSTOMER` blocker whose field has no catalog entry is copied with resolution `HUMAN_REVIEW` into `pending_blockers` and counted as unknown. No blocker is dropped.
- Topic code is the blocker `field` (the RF-05 example uses `monthly_payment_capacity`). The variant comes from the blocker: type `CONTRADICTION` → contradiction variant; `detail == "UNCONFIRMED"` → confirmation variant; otherwise the missing variant. Two blockers with the same field give one topic whose `blocker_refs` merges their rule ids. Output order follows the order of the blockers (Go sorts them by rule id, then field).
- Catalog content (pt-BR, user-facing; codes and identifiers stay in English):

  | Field | MISSING | UNCONFIRMED | CONTRADICTION |
  |---|---|---|---|
  | `monthly_payment_capacity` | title "Capacidade mensal de pagamento" | confirmation question | clarification question |
  | `renegotiation_objective` | title "Objetivo da renegociação" | confirmation question | clarification question |
  | `declared_monthly_income` | — | — | title "Renda mensal declarada" with a clarification question |
  | `contract_id` | title "Contrato a renegociar" with a "which contract" question | — | — |

  Every entry has a non-empty `title`, `description` and `question`; every question ends with `?`. The exact wording is written in `investigation.py` and covered by `test_catalog_entries_are_complete`.
- Simulation request (Step C): `contract_id` = `readiness.resolved_contract_id`; `conditions_version` = the fact of that name; `objective` = `state.intent.type`; `monthly_capacity_cents` = the capacity fact; `context_version` = `state.context_version`. If a `READY` readiness cannot produce this request (a field is missing), that is a contract violation of the case, not a retry: controlled failure `CONTRACT_VIOLATION`.
- Simulation validation: the result must have the `context_version`, `contract_id`, `objective` and `conditions_version` that were sent; any difference is a controlled failure `CONTRACT_VIOLATION`. A result with status `STALE_CONTEXT`, `NO_SCENARIOS` or `ERROR` is passed on inside `simulation` and also adds a `ResponseError` with the status as code. `fits_capacity` stays an indicator (DP-01); no scenario is removed, ranked or chosen.
- Response Validation (Step E) rules, all checked on the built response: `RV1` contract valid (Pydantic, including `simulation` only with `READY` and equal versions); `RV2` topics come only from `ASK_CUSTOMER` blockers and each `blocker_refs` entry is a rule id of that readiness result; `RV3` every blocker of the readiness result is either behind a topic or in `pending_blockers`; `RV4` `UNSUPPORTED` and `ERROR` have no topics and no simulation; `RV5` `UNSUPPORTED` has the `HUMAN_REFERRAL` error; `RV6` `evidence` equals the facts, hypotheses and conflicts of the state; `RV7` `context_version` equals the record's. A violated rule produces the controlled failure, and the violated rule ids go to the `response.validation` event.
- Persist (Step F): `save_decision(session_id, record.context_version, response)` runs before the response is returned, for every outcome, including a controlled failure. The version guard of RF-05 applies: a stale version raises `SessionConflictError` (`SESSION_CONFLICT`), the worker returns nothing, and RF-09 decides what the caller sees.
- Controlled failure shape: `readiness` = `ReadinessResult(status=ERROR, context_version=state.context_version, resolved_contract_id=None, rules=[], blockers=[], errors=[ReadinessErrorEntry(rule_id="SYSTEM", code=<code>, message=<fixed text>)])`, `errors=[ResponseError(code, message)]`, no topics, no simulation. Messages are fixed texts without values or causes.
- Money stays integer cents end to end; logs never carry amounts (docs/observability.md, Privacy).

**Requirements / UX Flows.** No UI. Flow for RF-09: build `CallContext(trace_id, session_id, manager_id, Role.DECISION)` → `DecisionWorker.run(ctx, record)` after RF-07 saved the state → receive a persisted `DecisionResponse` or a `SessionConflictError`. The manager sees topics and scenarios only through RF-11. A new message starts a new run that reloads state; there is no waiting loop (HLD §7).

**Error Handling.**

| Case | Detection | Response | Logged |
|---|---|---|---|
| Readiness call fails (`MCP_TIMEOUT`, `MCP_UNAVAILABLE`, `NOT_AUTHORIZED`, `NOT_FOUND`, `INVALID_ARGS`, `INTERNAL`, `CONTRACT_VIOLATION`) | `AppError` from the client (already retried by the client for transport errors) | Controlled failure with the same code; decision persisted | `readiness.result` status=error with the code; `mcp.call` from the client |
| Simulation call fails | `AppError` from the client | Readiness kept as returned; `simulation` null; `ResponseError` with the code | `simulation.result` status=error |
| Simulation does not match what was sent | Step C validation | Controlled failure `CONTRACT_VIOLATION` | `simulation.result` status=error |
| Simulation status `STALE_CONTEXT`, `NO_SCENARIOS`, `ERROR` | Result status | Passed on in `simulation` plus a `ResponseError` | `simulation.result` with the status |
| Readiness `ERROR` or `UNSUPPORTED` | Result status | Routes `CONTROLLED_FAILURE` / `HUMAN_REFERRAL` | `routing.decision` |
| A `READY` case lacks a field for the simulation request | Request builder | Controlled failure `CONTRACT_VIOLATION` | `simulation.result` status=error |
| Response fails validation | Step E | Controlled failure `CONTRACT_VIOLATION` | `response.validation` valid=false with rule ids |
| Stored version differs (concurrent run) | `save_decision` updates 0 rows | `SessionConflictError` raised, nothing returned | `persist.decision` status=error, conflict |
| Database failure on persist | `AppError(INTERNAL)` | Raised | `persist.decision` status=error |
| `state.context_version != record.context_version` | Step D | Controlled failure `CONTRACT_VIOLATION` | `response.validation` valid=false |

## 2. Architecture Impact

**Affected components:** new package `api/app/decision/` (Section 4), new tests under `api/tests/decision/`. Read-only use of `api/app/contracts/`, `api/app/mcp_client/`, `api/app/session/`, `api/app/observability/`, `api/app/errors.py`. `docs/STATUS.md` (row RF-08). No change to `api/pyproject.toml`, `Makefile`, the Go server, the database or the contracts.

```mermaid
flowchart LR
    Caller["RF-09 graph node (later)"] -->|"run(ctx, record)"| Worker["DecisionWorker"]
    Worker --> Input["build_readiness_request"]
    Input --> Client["McpClient (role DECISION)"]
    Client -->|"validate_decision_readiness"| Go["Go MCP server"]
    Worker --> Route["route_for (match/case)"]
    Route -->|"NOT_READY"| Topics["build_topics + TOPIC_CATALOG"]
    Route -->|"READY"| Sim["build_simulation_request + validate_simulation"]
    Sim --> Client
    Client -->|"simulate_renegotiation"| Go
    Route -->|"ERROR or UNSUPPORTED"| Fail["controlled response"]
    Topics --> Build["build_response"]
    Sim --> Build
    Fail --> Build
    Build --> Validate["validate_response (RV1..RV7)"]
    Validate --> Persist["SessionRepository.save_decision"]
    Persist --> DB[("sessions.decision")]
    Worker -.-> Obs["Observer events"]
```

**Patterns followed (observed):**
- Frozen Pydantic models with `extra="forbid"`, strict ints for money: `api/app/contracts/common.py`.
- Steps as plain functions; side effects only through ports (`Protocol`): `api/app/session/repository.py` (`SessionRepository`), `api/app/mcp_client/client.py` (`ToolTransport`).
- Typed `AppError` with stable `ErrorCode`, safe messages without values: `api/app/errors.py`.
- Events through `make_event` and an `Observer`, `step` = first word of the event, forbidden-key guard: `api/app/observability/events.py`, `api/app/session/repository.py` (`_emit`).
- `NullObserver` default and `observer if observer is not None else NullObserver()` (not `or`, because the store defines `__len__`): `api/app/rag/service.py`.
- pytest with fakes over mocks, `parametrize` for rules, integration tests marked `integration` against the compose stack: `api/tests/mcp_client/test_client.py`, `api/tests/mcp_client/test_client_against_go_server.py`.
- `ruff` and `mypy --strict` over `api/app` and `api/tests`: `api/tests/test_quality.py`, `Makefile`.
- Files under 400 lines, one responsibility per module (docs/guidelines.md).

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Where the worker lives | Plain functions plus one `DecisionWorker` class that holds the ports, in `api/app/decision/` | One LangGraph node with the logic inside | The logic is testable without LangGraph; RF-09 wraps `run` in a node |
| Inputs the state does not carry (`conditions_version`, `contract_id`) | Read from facts of the same name (Section 6) written by RF-07 | Add fields to `ValidatedContextState` or `Sources` | No change to the RF-05 contract or its schema snapshots; RF-07 must write the fact (recorded as a requirement) |
| Objective and capacity confirmation | `confirmed` flag of the matching fact; objective value from `state.intent.type` | A new `confirmed` field on `Intent` | Reuses the existing model; an intent without a confirmed fact stays unconfirmed, so readiness asks |
| Failure on MCP error | Valid `DecisionResponse` with synthetic readiness `ERROR` (`rule_id` `SYSTEM`) | Raise to the caller | The manager always gets a structured answer; the synthetic readiness is not a Go result, so the response states the source in `errors[]` |
| `UNSUPPORTED` hand-off | `ResponseError` code `HUMAN_REFERRAL` | New field on `DecisionResponse` | No contract change; RF-11 renders it by code |
| Topic identity | Code = blocker field, one topic per field, refs merged | One topic per blocker | Matches the RF-05 example; the manager is not asked the same thing twice |
| Persist on every outcome | `save_decision` also for controlled failures | Persist only successful decisions | `/debug` and the next run can see why a run failed; a conflict still aborts |
| Retries | None in the worker; the client already retries transport errors | A second retry layer | Bounded calls (guidelines rule 7); a failed call becomes a controlled failure |
| Language of catalog text | pt-BR for title, description and question | English | The demo and UI are in Portuguese (PRD §7); identifiers stay in English |

**Assumptions.**
- (inferred) The facts `conditions_version`, `contract_id`, `monthly_payment_capacity` and `renegotiation_objective` follow Section 6; RF-07 writes them. Where more than one fact has the same field, the last one in the list wins.
- (inferred) A capacity fact whose value is not a positive integer within `MAX_CENTS` is treated as absent, so readiness answers `MISSING_FIELD` instead of the call failing with `INVALID_ARGS`.
- (inferred) Conflicts: only entries whose field matches the `VersionTag` pattern are sent; blocking conflicts first; at most 20 (the Go limit). The number dropped is logged.
- (inferred) The `UNCONFIRMED` and `CONTRADICTION` wording, the `SYSTEM` rule id, the code `HUMAN_REFERRAL` and the names `RV1..RV7`.
- (inferred) `Route` is an internal enum (`SIMULATE`, `INVESTIGATE`, `CONTROLLED_FAILURE`, `HUMAN_REFERRAL`); RF-09 may log the same value.
- (inferred) The acceptance criteria below are numbered by this spec: the PRD has no per-feature acceptance list, so they come from the PRD §4 row of RF-08, the demo scenarios of PRD §7 (1 to 5), docs/security.md (T3, T7, T8, T9) and docs/observability.md.
- No cross-feature criterion with RF-08 as consumer exists in the PRD; the hand-off tests of Section 7 are added by this spec because RF-08 consumes RF-02, RF-03, RF-04 and RF-05.

**Traceability.** PRD §4 (RF-08 row: readiness call, routing, Investigation Topics, simulation request/validation, Response Builder/Validation, persist decision) → Section 1 Included; PRD §5 (depends on RF-03, RF-04, RF-05) → Consumes; PRD §7 scenarios 1 to 5 → AC-1 to AC-5; HLD §4 → routing table and steps; ADR-005 → catalog and blocker handling; ADR-007 → cents; ADR-008 → role and `manager_id`; docs/observability.md → events; docs/security.md T7 to T9 → validation rules; RF-03 and RF-04 specs → tool contracts; RF-05 spec → Provides.

**ADR candidates.** None: the decisions follow ADR-001, ADR-005, ADR-006 and ADR-008. If the owner prefers `conditions_version` as a field of `Sources` instead of a fact, that changes an RF-05 contract and would need an ADR.

## 4. Component Overview

### Backend (Python)

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/app/decision/__init__.py` | New | Public surface | Export `DecisionWorker`, `DecisionPorts`, `Route` |
| `api/app/decision/readiness_input.py` | New | Step A request | `build_readiness_request(state)`: facts to confirmation flags, capacity and conditions, conflicts mapping and capping |
| `api/app/decision/routing.py` | New | Routing | `Route` enum, `route_for(status)` with exhaustive `match/case` |
| `api/app/decision/investigation.py` | New | Step B | `TOPIC_CATALOG`, `build_topics(blockers)`, `TopicsOutcome` (topics, pending blockers, duplicates removed, unknown count) |
| `api/app/decision/simulation.py` | New | Step C | `build_simulation_request`, `validate_simulation`, `DecisionInputError`, status-to-error mapping |
| `api/app/decision/response.py` | New | Steps D and E | `build_response`, `validate_response` (RV1..RV7), `failure_response`, `human_referral_error` |
| `api/app/decision/worker.py` | New | Orchestration | `DecisionWorker.run`, ports (`DecisionMcp`), event emission, persist, error-to-controlled-failure mapping |

### Documentation

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `docs/features/RF-08-decision-worker/spec.md` | New | This spec | — |
| `docs/features/RF-08-decision-worker/plan.md` | New | Plan | — |
| `docs/STATUS.md` | Modified | Central status | RF-08 row and criteria section |

### Tests

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/tests/decision/__init__.py` | New | Package marker | — |
| `api/tests/decision/states.py` | New | State builders | Fictional `ValidatedContextState` builders for the demo scenarios |
| `api/tests/decision/fakes.py` | New | Fakes | `FakeDecisionMcp`, `InMemorySessionRepository` (records `save_decision` calls) |
| `api/tests/decision/test_readiness_input.py` | New | Step A | Facts and conflicts mapping |
| `api/tests/decision/test_routing.py` | New | Routing | One route per status |
| `api/tests/decision/test_investigation.py` | New | Step B | Catalog, dedupe, preserved blockers |
| `api/tests/decision/test_simulation.py` | New | Step C | Request building and result validation |
| `api/tests/decision/test_response.py` | New | Steps D, E | Shapes and RV rules |
| `api/tests/decision/test_worker.py` | New | Orchestration with fakes | Order of calls, failures, persist |
| `api/tests/decision/test_events.py` | New | Observability | Events, correlation, privacy |
| `api/tests/decision/test_handoff_go_server.py` | New | Hand-off | Real Go server and real Postgres |

## 5. API Contracts

No HTTP endpoint. The public contract is a Python function; the data objects are the existing RF-05 models.

```python
class DecisionMcp(Protocol):  # satisfied by McpClient
    async def validate_decision_readiness(self, ctx: CallContext, req: ReadinessRequest) -> ReadinessResult: ...
    async def simulate_renegotiation(self, ctx: CallContext, req: SimulationRequest) -> SimulationResult: ...

class DecisionWorker:
    def __init__(self, mcp: DecisionMcp, sessions: SessionRepository, observer: Observer | None = None) -> None: ...
    async def run(self, ctx: CallContext, record: SessionRecord) -> DecisionResponse: ...
```

- Input: `ctx.role` must be `Role.DECISION` (otherwise the client raises `TOOL_NOT_ALLOWED`, which becomes a controlled failure); `record.state` is the state RF-07 saved; `record.context_version == record.state.context_version`.
- Output: a `DecisionResponse` already persisted in `sessions.decision`.
- Raises: `SessionConflictError` (stale version) and `AppError(INTERNAL)` (database). Nothing else escapes.

Readiness request built for the happy path (cus-001):

```json
{ "customer_id": "cus-001", "context_version": 4, "contract_id": null,
  "conditions_version": "cv-2026-12-01", "objective": "REDUCE_INSTALLMENT",
  "objective_confirmed": true, "monthly_capacity_cents": 120000, "capacity_confirmed": true,
  "conflicts": [] }
```

Response when capacity is missing (NOT_READY, scenario 2):

```json
{
  "schema_version": "1", "session_id": "5b7f3c1e-0d52-4a8e-9a47-6c2f8b1d9e10", "context_version": 4,
  "readiness": { "schema_version": "1", "status": "NOT_READY", "context_version": 4,
    "resolved_contract_id": "ctr-001",
    "rules": [ { "rule_id": "R5", "result": "BLOCK" } ],
    "blockers": [ { "rule_id": "R5", "field": "monthly_payment_capacity", "type": "MISSING_FIELD",
                    "resolution": "ASK_CUSTOMER", "detail": "MISSING" } ],
    "errors": [] },
  "investigation_topics": [ { "code": "monthly_payment_capacity", "title": "Capacidade mensal de pagamento",
    "description": "Valor que o cliente consegue pagar por mês sem comprometer o orçamento.",
    "question": "Quanto o cliente consegue pagar por mês, sem apertar o orçamento?",
    "blocker_refs": ["R5"] } ],
  "pending_blockers": [], "simulation": null, "evidence": { "facts": [], "hypotheses": [], "conflicts": [] },
  "errors": []
}
```

Response for an unsupported journey (scenario 5): `readiness.status` `UNSUPPORTED`, `investigation_topics` `[]`, `simulation` `null`, `errors` `[ { "code": "HUMAN_REFERRAL", "message": "Jornada não suportada: encaminhar para atendimento humano." } ]`.

Controlled failure (MCP down): `readiness` `{ "status": "ERROR", "rules": [], "blockers": [], "resolved_contract_id": null, "errors": [ { "rule_id": "SYSTEM", "code": "MCP_UNAVAILABLE", "message": "Serviço de dados indisponível." } ] }`, `errors` `[ { "code": "MCP_UNAVAILABLE", "message": "Serviço de dados indisponível." } ]`, `simulation` `null`.

Error body format: unchanged. Domain errors never leave the worker except the two listed above.

## 6. Data Model

No table, column or migration. The worker writes only `sessions.decision` (JSONB, RF-01 table, `app_rw` role) through `SessionRepository.save_decision`, guarded by `context_version` (RF-05). The persisted JSON is `DecisionResponse.model_dump(mode="json")`.

**Fact conventions the worker reads** (requirement on RF-07; fields of `ValidatedContextState.facts`):

| Fact `field` | `value` | `confirmed` | Used for |
|---|---|---|---|
| `monthly_payment_capacity` | integer cents (positive, within `MAX_CENTS`) | required for `capacity_confirmed` | `monthly_capacity_cents`, `capacity_confirmed` |
| `renegotiation_objective` | any (the objective value comes from `state.intent.type`) | required for `objective_confirmed` | `objective_confirmed` |
| `conditions_version` | string matching `VersionTag`, source `mcp` | ignored | `conditions_version` of both tool requests |
| `contract_id` | string matching `Id` (optional) | ignored | `contract_id` of the readiness request; absent means Go resolves a single contract |

Any other fact is ignored by the worker (it stays in `evidence`). A value of the wrong type is treated as absent.

**Events** (all `status` `ok` or `error`, `component` `python`, correlated by `trace_id`):

| Event | `step` | `data` keys (no text, no amounts) |
|---|---|---|
| `readiness.result` | `readiness` | `status`, `blocker_fields`, `resolutions` (counts), `resolved_contract` (bool), `conflicts_sent`, `conflicts_dropped` |
| `routing.decision` | `routing` | `route`, `readiness_status` |
| `investigation.result` | `investigation` | `topic_codes`, `duplicates_removed`, `unknown_blockers`, `pending_blockers` (count) |
| `simulation.result` | `simulation` | `status`, `scenario_count`, `fits_capacity` (list of bool), `conditions_version`, `stale` (bool) |
| `response.validation` | `response` | `valid`, `violated_rules` |
| `persist.decision` | `persist` | emitted by the RF-05 repository |

## 7. Testing Strategy

Criteria (numbered by this spec; see the assumptions in Section 3). All run under `pytest`; the ones marked "integration" need the compose stack, a seeded database and the Go server (`make up`, `bash db/seed.sh`), like `api/tests/mcp_client/test_client_against_go_server.py`.

| ID | Criterion | Proof | Tests |
|---|---|---|---|
| AC-1 | Scenario 1: facts with objective and capacity, confirmed → `READY` → simulation `SUCCESS` with scenarios A and B and `fits_capacity` flagged; response valid and persisted | fake and real | `test_worker.py::test_ready_calls_readiness_then_simulation_in_order`, `test_response.py::test_ready_success_response_shape`, `test_handoff_go_server.py::test_cus001_ready_and_simulation_success` |
| AC-2 | Scenario 2: no capacity → `NOT_READY` → topic `monthly_payment_capacity` with its natural question; no simulation call | fake and real | `test_investigation.py::test_missing_capacity_gives_capacity_topic_with_question`, `test_worker.py::test_not_ready_never_calls_simulation`, `test_handoff_go_server.py::test_cus002_missing_capacity_gives_capacity_topic` |
| AC-3 | Scenario 3: income conflict (conversation × MCP) → blocking `CONTRADICTION` → clarification topic; no simulation | fake and real | `test_readiness_input.py::test_conflicts_mapped_capped_and_invalid_fields_dropped`, `test_investigation.py::test_income_contradiction_topic`, `test_handoff_go_server.py::test_cus003_income_conflict_gives_clarification_topic` |
| AC-4 | Scenario 4: stale balance → `REFRESH_SYSTEM` blocker preserved in `pending_blockers`, no topic for it; the next run calls readiness again | fake and real | `test_investigation.py::test_only_ask_customer_become_topics_others_preserved`, `test_worker.py::test_second_run_calls_mcp_again`, `test_handoff_go_server.py::test_cus004_stale_balance_preserves_refresh_system`, `::test_cus004_second_run_requeries` |
| AC-5 | Scenario 5: `UNSUPPORTED` → no topics, no simulation, `HUMAN_REFERRAL` error | fake and real | `test_response.py::test_unsupported_has_referral_and_no_topics`, `test_worker.py::test_unsupported_and_error_never_call_simulation`, `test_handoff_go_server.py::test_cus005_unsupported_human_referral` |
| AC-6 | Routing is exhaustive; an MCP failure at either call becomes a controlled failure, never an exception | fake | `test_routing.py::test_each_status_has_one_route`, `::test_unknown_status_raises`, `test_worker.py::test_mcp_failure_returns_controlled_failure`, `::test_simulation_mcp_failure_keeps_readiness_and_reports_error`, `test_response.py::test_failure_response_is_valid_and_has_synthetic_readiness`, `test_handoff_go_server.py::test_unlinked_manager_gets_controlled_failure` |
| AC-7 | Topic catalog: only `ASK_CUSTOMER` blockers become topics, deduplicated with merged refs; unknown blockers become `HUMAN_REVIEW`; nothing dropped; deterministic order; catalog complete | fake | `test_investigation.py::test_unconfirmed_variant_uses_confirmation_question`, `::test_topics_are_deduplicated_and_merge_blocker_refs`, `::test_unknown_ask_customer_blocker_becomes_human_review`, `::test_catalog_entries_are_complete`, `::test_output_is_deterministic_and_ordered` |
| AC-8 | The simulation request is built only from the validated state and the readiness result; the result is checked against what was sent; non-success statuses are passed on with an error | fake | `test_readiness_input.py::test_builds_request_from_confirmed_facts`, `::test_unconfirmed_objective_and_capacity_flags_false`, `::test_malformed_capacity_fact_is_treated_as_absent`, `::test_request_fields_come_only_from_state`, `test_simulation.py::test_builds_request_from_state_and_readiness`, `::test_missing_input_raises_decision_input_error`, `::test_result_mismatch_is_contract_violation`, `::test_non_success_statuses_become_response_errors` |
| AC-9 | Response validation RV1..RV7; an invalid response becomes a controlled failure and is reported | fake | `test_response.py::test_validation_rejects_each_violation`, `::test_evidence_is_copied_from_state`, `::test_not_ready_response_shape`, `test_worker.py::test_invalid_response_after_build_falls_back` |
| AC-10 | The decision is saved with the state's version before returning; a stale version raises and returns nothing; a real round trip through `sessions` | fake and real | `test_worker.py::test_decision_saved_before_return_with_state_version`, `::test_session_conflict_propagates_and_returns_nothing`, `test_handoff_go_server.py::test_decision_persisted_and_readable_by_session_repository` |
| AC-11 | Events share one `trace_id`, carry the common fields and the keys of Section 6, and contain no text or amounts | fake | `test_events.py::test_run_emits_events_with_one_trace_id`, `::test_events_carry_no_content_or_amounts`, `::test_investigation_event_counts`, `::test_validation_failure_event` |
| AC-12 | The worker calls only the `DECISION` tools (never `get_customer_context`); the `trace_id` it sends reaches Go (already proven by RF-05 AC-12) | fake | `test_worker.py::test_only_decision_tools_are_called` |

**Proof (added by us).** AC-1 to AC-5, AC-6 (last test), AC-10 are `both` in the sense that a fake test proves the logic and an integration test proves the hand-off with the real Go server; all others are `fake`. No criterion depends on a model provider or an agent under test.

**Live check: not applicable.** The Decision Worker has no LLM (ADR-006); the only external systems are the Go server and PostgreSQL, which run locally in the integration tests. No key, no cost.

**Verification script: not applicable.** No criterion depends on the DOM; RF-08 has no UI and no route. The end-to-end demo scenarios are verified in RF-09 and shown in RF-11.

**Hand-off tests (RF-08 is the consumer).** Each drives the real output of the provider into the worker, without mocking the contract between them. File: `api/tests/decision/test_handoff_go_server.py` (marker `integration`). Customers and managers are the seed of RF-01 (`cus-001..005`, `mgr-001`, unlinked `mgr-002`), the same cases as the Go integration tests of RF-03 and RF-04.
- RF-03 → RF-08, `validate_decision_readiness`: `test_cus002_missing_capacity_gives_capacity_topic`, `test_cus003_income_conflict_gives_clarification_topic`, `test_cus004_stale_balance_preserves_refresh_system`, `test_cus005_unsupported_human_referral` (the real blockers reach the catalog and the response).
- RF-03 + RF-04 → RF-08, `resolved_contract_id` and `conditions_version` from readiness to simulation: `test_cus001_ready_and_simulation_success` (the real readiness result feeds the simulation request; the real simulation reaches `DecisionResponse`).
- RF-02 → RF-08, `conditions_version`: `test_cus001_ready_and_simulation_success` builds the `conditions_version` fact from a real `get_customer_context` call (role `CONTEXT`), so the value that RF-07 will copy is the one Go accepts.
- RF-05 → RF-08, session and client: `test_decision_persisted_and_readable_by_session_repository` (save state, run, load the session, compare the decision), `test_unlinked_manager_gets_controlled_failure` (the real `NOT_AUTHORIZED` from Go).
- RF-08 is the **provider** for RF-09 and RF-11: covered by the hand-off tests of RF-09 and RF-11, implemented after this feature.

**Test data and fixtures.** `api/tests/decision/states.py` builds `ValidatedContextState` objects for the five demo customers (facts, intent, conflicts) with a fixed `session_id` per case. `api/tests/decision/fakes.py` has `FakeDecisionMcp` (scripted readiness and simulation results or errors, records the order of calls) and an in-memory `SessionRepository` that records `save_decision`. Integration tests use the `db_conn` and `env_file_values` fixtures of `api/tests/conftest.py` and a session id created per test.

**Not tested here:** the LangGraph node and graph, `/debug/*` and the 403 (RF-09); the facts extraction and the writing of the `conditions_version` and `contract_id` facts (RF-07); the UI (RF-11); evals and metrics over many runs (RF-12); retries and timeouts of the client (RF-05); behaviour under concurrent load beyond the stale-version test.
