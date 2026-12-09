# Evaluation: RF-14 Evals sync to Langfuse (optional)

## Cycle 1 of 4: needs human
Date: 2026-12-09
Commit evaluated: 6153952, branch feat/RF-14-evals-langfuse-sync, base d2cd49c (merge-base with main)
Judging: model-assisted (a gate fired, a live check exists)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | partial | `ruff check app tests evals` clean; `mypy --strict app evals` clean (79 files); `pytest tests` in api: 515 passed, 5 skipped, 67 errors. All 67 errors are DB or stack fixtures (`.env.local` absent from this worktree: decision, e2e, mcp_client, rag, session, test_eval_rag). No failure, none in an RF-14 test. `../tests` run only by path: `foundation/test_repo_hygiene.py` 9 passed; `test_db_schema.py` and `test_stack_smoke.py` skipped on purpose (need the database or the stack) |
| Named tests exist and ran | pass | All 13 AC tests plus hand-off named in the spec exist and PASSED (verbose run: test_eval_langfuse_cli.py 11, test_eval_langfuse_sync.py 13); live test collected and SKIPPED as designed |
| Test diff against the base | pass | `git diff d2cd49c..HEAD -- api/tests`: 3 new files, 0 deleted lines, no skip or xfail except the live-tier skip |
| Architecture contracts | pass | No architecture test config in the diff; `test_no_eval_file_over_400_lines` passes |
| Component Overview | pass | 8 of 8 files present (module, `__main__` hook, 3 test files, observability.md, evaluation.md, ADR-018); `pyproject.toml`, `uv.lock`, `.env.example`, Makefile, dataset and reports untouched |
| Live evidence | pending | `evidence/live-*.md` absent; live check not run (instructed) |

### Criteria
- ✓ AC-1 flag off identical to RF-12. Beyond the repo test (flag unset vs `false` vs `no`, import guards, subprocess check that `langfuse` is not in `sys.modules`), I ran the RF-12 code (`git archive a184be4` in a scratch folder) and the current code with the same fixed time and commit, `--suite analyzer`: exit code 0, stdout hash and both report file hashes are identical. `git diff a184be4..HEAD -- evals/` is empty, so `baseline.json` and `baseline.md` are untouched; `test_committed_baseline_untouched` passes. Limit: the rag suite was not compared (needs the database).
- ✓ AC-2 package missing: exit 2 before any suite (`run_suites` replaced by a function that fails if called), install hint on stderr.
- ✓ AC-3 missing key, bad host, bad flag value: exit 2, no files written, variable named, values (`sk-test`, `pk-test`, host, flag) absent from stderr. Four parametrized cases.
- — AC-4 (live pending: no evidence file; live test not run). With fakes: `test_items_cover_all_cases_with_prefixed_ids`, `test_second_sync_reuses_same_ids`, `test_items_synced_even_with_split_filter`, `test_real_sink_calls_sdk_names_and_replays` pass.
- ✓ AC-5 held-out flagged (`metadata.heldout`, tag `heldout`), tune not; `evals/` untouched so the manifest hash is unchanged.
- — AC-6 (live pending: same reason). With fakes: `test_run_name_and_metadata`, `test_fake_mode_marked_recorded`, `test_aborted_report_has_no_run` pass. The aborted test asserts `build_runs == []` and, through `sync_to_langfuse`, 0 runs with items still synced.
- ✓ AC-7 case scores, null omitted, run-level `<metric>.<split>` scores.
- ✓ AC-8 no secrets or model text: sentinel keys, host and a recorded model text are absent from the serialized payload received by the fake client, run through the real `main`. Code review of `langfuse_sync.py`: errors print only `type(exc).__name__`; messages name the variable, never a value; the success line prints the configured host (not a secret, per spec).
- ✓ AC-9 backend failure keeps exit code and reports, one `langfuse.sync_error <Class>` line, flush bounded by a daemon thread joined for 5 s (`test_backend_failure_keeps_exit_code_and_reports`, `test_sink_construction_failure_keeps_exit_code`, `test_sink_failures_are_swallowed_with_class_only`, `test_flush_is_bounded`).
- ✓ Hand-off RF-12 report to the consumer (`test_handoff_rf12_report_reaches_fake_client`: real `main`, real dataset, recorded mode, fake client; 24 + 20 items and the analyzer run reach it with the run's `prompt_version`). Only the rag run was not exercised, because there is no database here (by the spec's own wording).

Exit code paths: 2 (preflight, bad flag) confirmed; 3 (`aborted_cost_cap`) preserved in `main` (`EXIT_ABORTED` return unchanged, sync runs before it and cannot alter it). `ConfigError` is now also caught in the main handler, so any other `ConfigError` raised inside the run also exits 2 (it was not caught before); judged harmless and consistent with the usage-error path.

### Application run
- CLI `python -m evals --suite analyzer`, flag off, old vs new code: see AC-1. No HTTP, page or migration surface in this feature; no verification script is applicable (spec Section 7).
- Flag on against the real Langfuse: not run (live check forbidden in this run).

### Gates
- security: fired (`api/evals/langfuse_sync.py`, `api/evals/__main__.py`). Approved by the owner: line `approved: security a405c95b...5c81 2026-12-09` in the owner-approvals file, and `gate-approval.md` quotes it. I recomputed `git diff d2cd49c..HEAD -- <the two paths> | sha256sum` and it equals `a405c95b6d73422915a80db375efebad1fc796aae56f565bd4b3646ad1275c81`. Later commits (4efdcf0, 6153952) touch only docs.
- adr: fired (ADR-018 added). Approved by the gate-approver under rule `adr-added`; recomputed hash of `docs/adr` equals `24b7606df8fac1cfdac24f1109281e171c3e2b9fb1084e0f95d8ad67260de599`.
- schema, dependencies, architecture-contract: not fired.

### Findings
1. No defect found in the code or the tests. The open items below are proof that cannot be produced in this worktree.

### Soft-fails
- The 67 api tests that need the database or the running stack errored on a missing `.env.local`, and `../tests` (db schema, stack smoke) were not run. This session may not start the stack or read `.env.local`. None of them touches RF-14 (the diff changes only `evals`, new tests and docs), but the full suite was not seen green fresh. The PR CI (stack and db tests) must close this.
- Live check `test_live_sync_to_langfuse` not run, by instruction: AC-4 and AC-6 stay `live pending` and there is no `evidence/live-langfuse-sync.md`.

### What I did not verify
- Real delivery to Langfuse US (dataset items, run, scores read back); the SDK call names against a live backend (only a fake client).
- The rag suite with the flag on and the byte-identity of the full (two-suite) flag-off run against RF-12.
- The baseline-protection test in a real-mode run.

### Who closes what
- Owner: run the live check with `LIVE_APPROVED=1` and the Langfuse US keys in the process environment, save the evidence (model, date, cost, commit, shortened output) under `evidence/`, then re-run verify-feature.
- CI on the PR: the stack and db tests that errored here.
