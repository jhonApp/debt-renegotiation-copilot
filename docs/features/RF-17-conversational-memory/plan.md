# RF-17. Conversational semantic memory (optional): Implementation Plan

Spec: docs/features/RF-17-conversational-memory/spec.md · Complexity: medium · Phases: 4

## Prerequisites

- RF-05, RF-06 and RF-07 are `success` in `docs/STATUS.md` (session contracts, the RAG it must stay separate from, the context worker it extends).
- **Sequencing:** implementation starts only after RF-16 (Langfuse step tracing) is merged into `main`, or on a branch rebased on it. Both features edit `api/app/composition.py` (RF-16 wires `trace_turns`, RF-17 wires `memory=`); resolve it once, adapting to the merged code and keeping both sides. RF-15 (web only) shares no code file. Spec work is documents only and needs no waiting.
- Work on branch `feat/RF-17-conversational-memory` in its own worktree, with its own port and a database named `agente_itau_claude_rf17_memory` (or the project prefix in use) created in the running Postgres container; never run the migration against a database that is not yours.
- No new dependency: `pyproject.toml` and `uv.lock` do not change, so the `dependencies` gate must not fire.
- New settings: `MEMORY_ENABLED` (default `false`), `MEMORY_MAX_CHARS` (600), `MEMORY_RETENTION_DAYS` (180). No key or secret is needed. No live check exists.
- Conventions: files under 400 lines (ADR-009), commit after each phase, tests added without weakening any existing assertion; shared test files only gain tests.
- Expected gates (computed by `gate-approver` from the diff, never by the implementer): `schema` (additive migration), `adr` (ADR-020), `security` (owner only, dossier prepared by the approver). `dependencies` and `architecture-contract` must not fire; there is no diff under `mcp-server/`.
- Before activating the flag outside tests, the owner re-runs the RF-12 evals with `MEMORY_ENABLED=true` (ADR-020). The plan never runs a model.

## Phase 1: Schema, models and pure rules

Goal: the table exists and the typed records, the rules and the consolidation are pure, tested code.
Covers: RF-17 (PRD row), AC-2 (validation part), AC-3 (pure part), AC-4 (validity part), AC-5 (relevance part), AC-12 (migration part).

1. **Migration 006** - Add the additive `customer_memories` table with its checks, the partial unique index for one active row per key, the idempotency index, the purge index and the grant to `app_rw` only, as in spec Section 6.
2. **Memory models** - Add the strict typed records that accept only the three keys, integer cents in range and the two objective values, so free text cannot be represented.
3. **Memory policy** - Add the keys, validity per key, topic terms, relevance rule, template rendering and the divergence check against the official income as pure functions.
4. **Memory consolidation** - Add the pure planner that turns the customer's active rows and this turn's candidates into inserts, superseded ids and expired ids, with the idempotent replay rule.

Done when: `test_models.py`, `test_policy.py`, `test_consolidate.py` pass and `test_customer_memories_migration_is_additive_and_idempotent` plus `test_mcp_ro_cannot_read_customer_memories` pass against the sandbox database, with the existing suites green.

## Phase 2: Persistence, service, flag and CLI

Goal: memories can be written, recalled, deleted and purged per customer, with every failure contained and no effect when the flag is off.
Covers: RF-17, AC-1, AC-2, AC-3, AC-4, AC-8 (service part), AC-9 (config part), AC-10, AC-11 (events part).

5. **Memory repository** - Add the Protocol and the Postgres adapter with parameterized SQL that always takes the customer first, applying a planned write in one transaction, plus recall, delete and purge, and an in-memory fake with the same scoping for tests.
6. **Memory service** - Add the `recall` and `remember` use cases that filter by validity and relevance, swallow errors, and emit `memory.recall` and `memory.write` events with counts and codes only.
7. **Settings** - Add the three settings with validation, the `__repr__` entry and `.env.example` lines, defaulting to off.
8. **Memory CLI** - Add the operator commands to delete by customer or key and to purge past retention, printing counts only.

Done when: `test_repository.py`, `test_service.py`, `test_cli.py`, `test_isolation.py` (repository and service cases), `test_privacy.py` and `test_config.py::test_memory_defaults_off` pass, with the existing suites green.

## Phase 3: Context integration and hand-off

Goal: with the flag on, a recalled memory reaches the Analyzer prompt as a labelled untrusted block and the validated facts of a turn are stored, with the flag off byte-identical.
Covers: RF-17, AC-1 (worker part), AC-5, AC-6, AC-7, AC-8, AC-9, AC-13.

9. **Context models, builder and input guardrails** - Let the untrusted block kind and the guarded input carry memory blocks and counts with defaults, let the builder accept optional memory blocks, reserve the memory budget before documents and render the `untrusted_memory` block with origin and capture date after them, scrubbed and neutralized, adding counts to the input event only when memories exist.
10. **Analyzer prompt** - Append the memory rule paragraph to the system prompt only when a memory block is present, so the prompt stays identical otherwise.
11. **Context worker** - Add the optional memory collaborator: recall after the RAG step with the official income and confirmed fields, and remember the validated turn facts only after a successful session save, swallowing every memory failure.
12. **Composition** - Build the memory service only when the flag is on, register its repository in the lifecycle and pass it to the worker; adapt to the RF-16 changes in the same function.
13. **Hand-off and context tests** - Add the worker-level tests of the block, budget, precedence, injection, failures and flag-off identity, and the two-session hand-off with the real worker.

Done when: `test_memory_context.py`, `test_handoff.py`, `test_composition.py::test_memory_not_built_when_disabled` and the isolation tests that use the worker pass, with the whole api suite, `make lint` and the Go golden fixtures test green.

## Phase 4: Documentation and ADR

Goal: the decision, its limits and the operating rules are documented where the project looks for them.
Covers: RF-17, AC-11 (privacy docs), AC-12 (separation), AC-14.

14. **ADR-020, DP-08 and docs** - Confirm ADR-020 matches the implemented behaviour (including the RF-12 evals requirement and the DP-08 trigger), add the memory threat to `docs/security.md`, the two events to `docs/observability.md`, the component and table to `docs/HLD.md`, and update the ADR range in `docs/README.md`.
15. **Docs guard test and final check** - Add the test that ADR-020 states decision, limits, retention and the embeddings reason, and confirm there is no diff under `mcp-server/`, `web/` or the API schemas.

Done when: `test_docs.py` passes and the full api suite, `make lint`, the foundation tests and the Go tests are green.
