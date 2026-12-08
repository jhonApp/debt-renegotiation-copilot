# Evaluation: RF-12 Evals

## Cycle 1 of 4: not verified against a real provider
Date: 2026-12-08
Commit evaluated: 6005e36, branch feat/RF-12-evals, base 2ec7258
Judging: model-assisted (medium complexity, live check, fired gate)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass | `ruff check app tests evals` clean; `mypy --strict app evals` clean (60 files); `pytest tests` 377 passed, 2 skipped (both live-tier); `pytest ../tests` 11 passed |
| Named tests exist and ran | pass | all 44 test names of Section 7 found by grep; none skipped except the live test `test_live_analyzer_eval_within_cap` (documented live tier); AC-5 and AC-7 files run verbose, all passed |
| Test diff against the base | pass | only additions plus `test_quality.py` widened to cover `evals` (mypy path widened to `app evals`); no deleted test, no loosened assertion, no new skip other than the live-tier skip |
| Architecture contracts | pass | no config of architecture tests touched; nothing changed under `api/app` (empty diff) |
| Component Overview | pass with one known gap | all code, dataset, Makefile, .gitignore, test_quality, docs/evaluation.md and test files exist; `evals/reports/baseline.json` and `baseline.md` do not exist (owner-approved live run pending); no eval file over 400 lines (largest 206) |
| Live evidence | pending | `docs/features/RF-12-evals/evidence/live-evals.md` does not exist: no evidence |

### Criteria
- ✓ AC-1 dataset loads and validates (test_eval_dataset.py, 7 named tests passed)
- ✓ AC-2 graders 1 and 2 (test_eval_graders.py)
- ✓ AC-3 graders 3, 4, 5 (test_eval_graders.py)
- ✓ AC-4 metric definitions, splits, null denominators (test_eval_metrics.py)
- ✓ AC-5 hand-off RF-07: `analyzer_run.py` imports and builds the real `app.context.ContextWorker`; test asserts the real worker event chain (validator, guardrail.input, llm.call, guardrail.output); 7 tests passed. The LLM is the recorded fake by design (fake proof per spec)
- ✓ AC-6 recorded defects fail the graders and the failed graders are named (test_eval_runner_fake.py, 2 passed)
- ✓ AC-7 hand-off RF-06: real `RagService`, `FastEmbedProvider` and `PostgresKnowledgeRepository` over the running Postgres, 4 passed (3 integration not skipped)
- ✓ AC-8 flow metrics and deferred list (test_eval_metrics.py, test_eval_report.py)
- ✓ AC-9 reports, baseline rules, exit code 0 (test_eval_report.py, test_eval_cli.py)
- — AC-10 real-mode safety: fake half passes (test_eval_real_mode_config.py, test_eval_cost_guard.py, 8 tests); live half pending, no evidence
- ✓ AC-11 `make evals` works without a key, usage errors exit 2 (test_eval_cli.py)
- ✓ AC-12 ruff and mypy --strict pass, files under 400 lines, `api/app` unchanged
- — AC-13 live pending: `test_baseline_live.py` is written and skipped; no evidence file, no baseline, no run (not run by this session by instruction)

### Application run
- CLI: exercised through the test suite (`test_eval_cli.py` runs the default fake mode over both suites and checks report paths, exit codes and the Makefile target). No separate manual run and no real-mode run.
- Verification script: not applicable (spec Section 7, no DOM).

### Gates
- security: fired (Makefile, api/evals/__main__.py, rag_run.py, report.py); approved by the owner, recorded in gate-approval.md (Run 2, 2026-12-07). Recomputed hash `5d1772c4ea5837022a00f7e2bf6d85c8e5fe293b576e7b7ea03192f3babeb73e` equals the recorded one.
- schema, adr, architecture-contract, dependencies: not fired (no migration, no docs/adr, no pyproject or package.json, no architecture config in the diff).

### Findings
1. No failure found. The two open items are the live ones: AC-10 live half and AC-13 need the owner's approved real run (`LIVE_APPROVED=1`, key and `LLM_MODEL` in the process environment), then `evidence/live-evals.md` and `evals/reports/baseline.json` and `baseline.md` committed.
2. Note: `mypy --strict tests` fails on a duplicate module name in `tests/rag/fakes.py`; this predates RF-12 (the project gate runs mypy over `app` and now `evals`). Not counted as a finding against this feature.

### Soft-fails
- Live checks (AC-10 live half, AC-13): not run by instruction; they block `success`.
- Manual real-mode CLI run: not done.

### What I did not verify
- Real model quality or the real cost behaviour of the cap against a provider.
- That the committed dataset labels are semantically correct beyond what the loader and graders check.
- The content of the future baseline report.
- An accidental env load by this session: one command that sourced `.env.local` was blocked by the permission system before it ran; no key was read or printed.
