# RF-05. Python core: Implementation Plan

Spec: docs/features/RF-05-python-core/spec.md · Complexity: complex · Phases: 4

## Prerequisites

- RF-01 is `success` and merged (schema, seed, roles `app_rw` and `mcp_ro`, compose stack, `api` stub). RF-02 is `success` and merged. **RF-03 and RF-04 must be merged into `main` before implementation starts**, so their golden files and tools exist for the hand-off tests (AC-2, AC-9). Merge in wave order (PRD §5).
- The `dependencies` gate fires: `pydantic`, `psycopg[binary,pool]`, `mcp` and `httpx` (runtime) and `pytest-asyncio`, `ruff` and `mypy` (dev) are new third-party modules. The `gate-approver` escalates them and the owner approves by hand. No migration (`schema` gate does not fire); the `security` gate fires only if a path it covers changes (database roles and connection settings are used, not changed).
- No Dockerfile, compose or `.env.example` change is expected: the new modules run only in tests until RF-09.
- Python tests run with `uv` and the `.venv` (`make test`); integration tests need the compose stack up (`make up`) with this session's database and ports from `.env.local` (see the global environment rules). Run `make seed` first.
- No LLM key and no live check are needed.
- Commit convention: English messages, one commit per phase, feature branch `feat/RF-05-python-core`, pull request into `main` with CI green (docs/adr/ADR-013-ci-cd-github-actions.md).

## Phase 1: Foundations: configuration, errors, tooling and observability

Goal: the Python package has validated configuration, typed errors, lint and type checks in `make check`, and a working `Observer` with its run store and metrics.

Covers: RF-05; AC-10, AC-11, AC-13.

1. **Dependencies and tooling** - Add the runtime and dev dependencies, the `ruff` and `mypy --strict` configuration and the pytest settings (async mode, `integration` marker), and extend `make test` and `make check` to cover the new tests and checks (spec Section 4).
2. **Configuration** - Read and validate the environment into a `Settings` object with the documented defaults (spec Section 1, Business Rules).
3. **Typed errors** - Define the `ErrorCode` enum, `AppError` and the specific exceptions with stable codes and safe messages (spec Section 1, Error Handling).
4. **Event model and observer** - Define the `Event` with its common fields and forbidden-key guard, the `Observer` protocol, the JSON Lines implementation and the composite observer (spec Section 1, Business Rules; docs/observability.md).
5. **Run store and metrics** - Implement the in-memory store of the last 200 runs with queries by `trace_id` and `session_id`, and the functions that compute the minimum metrics (spec Section 1, Business Rules).

Done when: `api/tests/test_config.py::test_load_defaults`, `::test_invalid_values_raise`, `api/tests/observability/test_observer.py::test_run_events_share_trace_id_and_common_fields`, `::test_jsonl_lines_are_valid_json`, `::test_forbidden_content_keys_are_dropped`, `api/tests/observability/test_store.py::test_store_keeps_last_200_runs`, `::test_query_by_trace_id_and_session_id`, `::test_metrics_runs_by_readiness_status`, `::test_metrics_step_percentiles`, `::test_metrics_mcp_error_rate`, `::test_metrics_lock_conflicts` and `api/tests/test_quality.py::test_ruff_and_mypy_pass` pass.

## Phase 2: Contracts

Goal: every boundary has a frozen, versioned Pydantic model, and the Go tool JSON parses into the Python models.

Covers: RF-05; AC-1, AC-2.

6. **Shared types and tool models** - Define the common base, the money and enum types, and the request, response and error models of the three MCP tools mirroring the Go JSON (spec Sections 3 and 5).
7. **State, analysis and decision contracts** - Define the session state, the LLM output and the HTTP contracts with their consistency rules (spec Section 5).
8. **Contract tests and snapshots** - Test validation, immutability, money rules and consistency, and commit the JSON Schema snapshots of the top-level contracts (spec Section 7, AC-1).
9. **Go fixture hand-off tests** - Parse the Go golden files of RF-02, RF-03 and RF-04 with the Python tool models and prove that an unknown field is rejected (spec Section 7, AC-2).

Done when: `api/tests/contracts/test_contracts.py::test_message_request_limits`, `::test_models_are_frozen`, `::test_money_fields_reject_floats_and_bools`, `::test_analysis_output_requires_evidence_refs`, `::test_decision_response_simulation_requires_ready`, `::test_decision_response_versions_must_match`, `::test_contract_json_schema_snapshots` and `api/tests/contracts/test_go_golden_fixtures.py::test_customer_context_golden_parses`, `::test_readiness_goldens_parse`, `::test_simulation_golden_parses`, `::test_unknown_field_is_rejected` pass.

## Phase 3: Session repository

Goal: session state is stored and read from PostgreSQL with the optimistic lock and the customer check, observable through events.

Covers: RF-05; AC-3, AC-4, AC-5.

10. **Repository port and record** - Define the `SessionRepository` port and the `SessionRecord`, with the load, save and save-decision semantics of spec Section 1.
11. **Postgres repository** - Implement the repository with psycopg async and the parameterized SQL of spec Section 6, the `app_rw` role, the call timeout, the empty state for a new session, the customer validation and the lock conflict handling, emitting `session.load` and `session.save` events.
12. **Repository integration tests** - Test the round trip, version increments, stale-version conflicts, the concurrent writers and the customer mismatch against the real database (spec Section 7).

Done when: `api/tests/session/test_session_repository.py::test_load_new_session_returns_empty_state_v0`, `::test_first_save_creates_version_1`, `::test_save_increments_version_and_roundtrips_state`, `::test_save_decision_persists`, `::test_stale_version_conflict_keeps_last_valid_state`, `::test_concurrent_saves_one_wins_one_conflicts`, `::test_concurrent_first_insert_one_wins` and `::test_load_rejects_session_of_another_customer` pass.

## Phase 4: MCP client and end-to-end hand-off

Goal: the Python client calls the three Go tools through the allowlist and returns typed models or typed errors, verified against the real server and with the `trace_id` visible in the Go logs.

Covers: RF-05; AC-6, AC-7, AC-8, AC-9, AC-12.

13. **Allowlist** - Define the worker roles and the allowlist that denies any tool outside the role before any I/O (spec Section 1, Business Rules).
14. **MCP client** - Implement the single client: argument validation, id injection from the call context, the SDK call with timeout, bounded retries on transport failures, mapping of the Go error body, validation of the result into the tool models, and `mcp.call` events (spec Sections 1 and 5).
15. **Client unit tests** - Test the allowlist, validation, id injection, retries, error mapping and malformed results with a fake transport (spec Section 7, AC-6, AC-7, AC-8).
16. **Hand-off tests against the Go server** - Call the real server for the three tools with the seed data, and prove that the `trace_id` sent by Python appears in the Go logs (spec Section 7, AC-9, AC-12).

Done when: `api/tests/mcp_client/test_allowlist.py::test_context_role_allows_only_get_customer_context`, `::test_decision_role_allows_readiness_and_simulation`, `api/tests/mcp_client/test_client.py::test_disallowed_tool_raises_before_network`, `::test_invalid_arguments_raise_invalid_args_before_call`, `::test_ids_are_injected_from_call_context`, `::test_timeout_retries_are_bounded`, `::test_connection_failure_retries_then_unavailable`, `::test_domain_error_is_not_retried`, `::test_error_body_maps_to_typed_app_error`, `::test_malformed_result_is_contract_violation`, `api/tests/mcp_client/test_client_against_go_server.py::test_get_customer_context_cus001_success`, `::test_unlinked_manager_is_not_authorized`, `::test_readiness_cus001_is_ready`, `::test_simulation_reference_case` and `api/tests/mcp_client/test_trace_id_reaches_go_logs.py::test_trace_id_appears_in_go_logs` pass. Live check: not applicable.
