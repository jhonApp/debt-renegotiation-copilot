# Evaluation: RF-12 Evals

## Cycle 2 of 4: success
Date: 2026-12-08
Commit evaluated: aa04f0b, branch feat/RF-12-evals, base 2ec7258
Judging: model-assisted (live check, fired gate)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite | pass | `ruff check app tests evals` clean; `mypy --strict app evals` clean (60 files); `pytest tests` 377 passed, 2 skipped (both live-tier, skipped because the env has no key); `pytest ../tests` 11 passed (venv python, from bash) |
| Named tests exist and ran | pass | unchanged since cycle 1 (`git diff c885b39..HEAD` touches no test); the only skips are the two documented live-tier tests |
| Test diff against the base | pass | unchanged since cycle 1 |
| Architecture contracts | pass | not touched |
| Component Overview | pass | `evals/reports/baseline.json` and `baseline.md` now exist (the cycle 1 gap is closed) |
| Live evidence | pass | `evidence/live-evals.md`: model `deepseek/deepseek-v4.1-flash-1017`, date 2026-12-08, cost US$0.0313 (run 1) and US$0.0109 (run 2), commit c885b39, shortened output. `git diff --name-only c885b39..HEAD` lists only `evidence/live-evals.md`, `evals/reports/baseline.json`, `evals/reports/baseline.md`, so the code the live run used is the code under test |

### Criteria
- ✓ AC-1 to AC-9, AC-11, AC-12: unchanged from cycle 1, tests re-run and passed
- ✓ AC-10 real-mode safety: fake half passed (8 tests); live half: real run completed at US$0.0313 against the US$0.25 cap, 101 calls, no abort; reports and evidence hold no key (grep of `evals/reports` for key patterns found nothing)
- ✓ AC-13 live baseline: `baseline.json` has status ok, llm_mode real, model, prompt_version `ctx-analyzer-v1`, dataset_version 1, k 3, commit c885b39, cost 0.03128, calls 101; `baseline.md` repeats them. The evidence numbers (intent 0.528, fact extraction 0.389, groundedness 1.000, unsupported 0.000, leaks 0, conflict detection 0.167, false conflicts 0, mean pass rate 0.486, pass_k 0.208) match `baseline.json` "all". The live test `test_live_analyzer_eval_within_cap` passed per the evidence (1 passed, 35 calls); this session did not re-run it, by instruction

### Application run
CLI covered by the test suite (test_eval_cli.py); no real-mode run by this session. Verification script: not applicable (no DOM).

### Gates
- security: fired; approved by the owner in the approval record (Run 2, 2026-12-07). Recomputed hash `5d1772c4ea5837022a00f7e2bf6d85c8e5fe293b576e7b7ea03192f3babeb73e` equals the recorded one, and the gated paths did not change after c885b39.
- schema, adr, architecture-contract, dependencies: not fired.

### Findings
1. No failure found.
2. Observation (not a failure): the baseline is weak (intent 0.528, pass_k 0.208, many fallbacks, retry_rate 0.556). The spec treats it as a measured starting point with no threshold. The analyzer flow reports 112 calls against 101 total calls, probably retries counted separately; not a defect by the spec.
3. Observation: from PowerShell `../tests` fails with "no usable bash found" (PATH); it passes from bash.

### Soft-fails
- none

### What I did not verify
- That the live numbers are reproducible: the live runs were not repeated (by instruction); the check relies on the owner's committed evidence and the reports' internal consistency.
- Model quality beyond the baseline, and the Tool Selection Accuracy and Resolution Rate metrics (deferred by the spec).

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
