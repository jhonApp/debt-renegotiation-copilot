# RF-14. Evals sync to Langfuse (optional): Implementation Plan

Spec: docs/features/RF-14-evals-langfuse-sync/spec.md · Complexity: simple · Phases: 3

## Prerequisites

- RF-10 (Observability adapters) and RF-12 (Evals) are `success` and on main: `require_package`, `INSTALL_HINT`, the `LANGFUSE_*` settings, the harness, the report and the baseline exist. Foundation is complete. RF-13 is independent; they share no files.
- Worktree and branch created by the owner or the orchestrator, based on main with the RF-14 row. Own database and port are not needed: the unit tests are offline and the RAG suite is skipped without a database.
- `langfuse` 5.3.0 is already in the extra `observability` and in the dev group, so `pyproject.toml` and `uv.lock` stay untouched (`dependencies` gate not expected). The implementer re-checks the SDK call names of spec Section 5 against the installed version before coding.
- The live check needs the owner's Langfuse keys (US host) and `LIVE_APPROVED=1` in the owner's own environment. The plan never runs it and never reads a key. Gates expected: `security` (new egress to an external service, waits for the owner), `adr` (ADR-018, autonomous); `schema` and `dependencies` not expected.
- Conventions: commit messages in English (`feat(RF-14): ...`), one commit per phase after `make lint` (ruff and mypy include `evals`) and the unit tests pass; existing tests are not edited to make them pass.

## Phase 1: Mapping and sink protocol

**Goal:** the dataset and the report can be turned into Langfuse items, runs and scores by pure functions, proven with a fake sink.

**Covers:** RF-14 (PRD sections 4, 6); AC-4, AC-5, AC-6, AC-7, AC-8 (fake part).

**Steps:**

1. **langfuse_sync mapping** - Add the module with the item, run and score builders and the `DatasetSink` protocol, following the rules and shapes of spec Sections 1 and 5 (prefixed ids, held-out flag, run name and metadata, null scores omitted, no run when aborted).
2. **Mapping tests** - Write the mapping tests and the fake sink with sentinel secrets, covering spec Section 7 AC-4 to AC-8 without any import of `langfuse`.

**Done when:** `test_eval_langfuse_sync.py` tests for AC-4 (items, same ids), AC-5, AC-6, AC-7 and AC-8 pass offline.

## Phase 2: Real sink and CLI hook

**Goal:** `python -m evals` syncs when the flag is on and is byte-identical to RF-12 when it is off.

**Covers:** RF-14 (PRD sections 4, 6); AC-1, AC-2, AC-3, AC-9, hand-off test, AC-4 and AC-6 (live check written).

**Steps:**

3. **LangfuseDatasetSink** - Add the real sink, the only code that imports the SDK lazily, with item upsert, one experiment run per suite with the replay task, and a flush bounded to 5 s (spec Sections 1, 3).
4. **Preflight and flag reading** - Add the flag parser and the fail-fast check for package, keys and host, mapped to exit 2 with messages that never carry a value (spec Section 1 rules).
5. **CLI hook** - Call the preflight before the suites and the sync after the reports are written, print the summary line, and swallow sync failures with the class-name line on stderr, leaving the exit code unchanged (spec Section 1 error handling).
6. **CLI tests and live check** - Write the CLI tests (flag off identity, committed baseline untouched, missing package, bad keys or host, backend failure, hand-off from the real harness) and the skipped-by-default live check (spec Section 7).

**Done when:** all of `test_eval_langfuse_cli.py` and `test_eval_langfuse_sync.py::test_flush_is_bounded` pass offline; `make lint` is green; the live check is collected and skipped; the existing RF-12 tests still pass unchanged.

## Phase 3: Documentation and decision record

**Goal:** a user can enable the sync, understand its limits, and the decision is recorded.

**Covers:** RF-14 (PRD sections 4, 6); documentation of AC-1 to AC-9; the pending live check.

**Steps:**

7. **Docs** - Add the "Evals sync to Langfuse" section to the observability guide and one paragraph to the evaluation guide (flag, datasets, run names, scores, region host, silent failures, one-way rule).
8. **ADR-018** - Record the one-way sync decision, extending ADR-015 (spec Section 3).

**Done when:** the full unit suite and `make lint` pass; docs and ADR exist; the live check `api/tests/test_langfuse_sync_live.py::test_live_sync_to_langfuse` is listed as pending for the owner in the evaluation.
