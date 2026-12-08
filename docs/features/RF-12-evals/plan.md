# RF-12. Evals: Implementation Plan

Spec: docs/features/RF-12-evals/spec.md · Complexity: medium · Phases: 4

## Prerequisites

- Features implemented on `main` (STATUS `success`): RF-05 (contracts, `Observer`, `InMemoryRunStore`, metric functions), RF-06 (`RagService`, seed corpus ingest, `recall_cases.json`) and RF-07 (`ContextWorker`, `LLMClient`, `FakeLLMClient`, `OpenRouterClient`, guardrails). RF-01 supplies the seed (`cus-001` to `cus-005`, `db/seed/docs`). RF-08 is not needed. RF-09 runs in parallel and must not be imported or edited: no change under `api/app/`, `api/app/config.py`, `.env.example`, `api/pyproject.toml` or `api/tests/conftest.py` (spec Section 3, overlap risk).
- Work in the worktree `D:/Project/agente-itau-rf12` on branch `feat/RF-12-evals`. Its own `.env.local` copied from the main checkout, with its own dev ports and, only if a database is needed, its own database name (`agente_itau_claude_rf12_...`); never touch another session's database. Run the heavy checks (`make test`) in series, never in parallel with other sessions.
- The compose Postgres (seeded) and the local embedding model must be available for the RAG hand-off tests of Phase 3.
- No new dependency, no migration, no ADR. Python 3.12, `ruff` and `mypy --strict` must stay clean over `app`, `tests` and `evals`; no file over 400 lines.
- Commits: one per phase, English messages in the style of the last commits (`feat(RF-12): phase N ...`), no force-push; the PR is opened only after `verify-feature` sets a final status.
- Live checks: `api/tests/test_baseline_live.py::test_live_analyzer_eval_within_cap` and the baseline run need `OPENROUTER_API_KEY`, `LLM_MODEL` and `LIVE_APPROVED=1` in the process environment, the cheapest model that supports structured output and a cost cap of US$0.25 (harness maximum). The plan never runs them: they need the owner's approval at run time, and the key is never read from a file, printed or logged.

## Phase 1: Dataset and contracts

**Goal:** the labelled dataset, its manifest and the recorded outputs exist, load through a validating loader and are covered by tests that need no key and no database.

**Covers:** RF-12 dataset deliverable (PRD §4); AC-1.

**Steps:**

1. **Data models** - Create the `evals` package and the frozen types for cases, manifest, repeat and case results and the report (spec Sections 5 and 6), so every later component shares one contract.
2. **Dataset loader** - Implement loading and validation of the JSONL files and the manifest, the check of `doc_ids` against the seed corpus, the closed tag set, the coverage of the required hard cases and the held-out hash rule (spec Section 1, Section 5).
3. **Dataset files** - Write the 24 Analyzer cases and the 20 retrieval cases with the composition of spec Section 6, including the six hard cases of docs/evaluation.md, and the manifest with the held-out hash.
4. **Recorded outputs** - Write the recorded model outputs for fake mode, one per Analyzer case, with the deliberate defects that later prove the graders can fail (spec Section 1, Fake mode). The dataset tests of AC-1 are written with this phase.

**Done when:** `api/tests/test_eval_dataset.py` (spec Section 7, AC-1) passes, with `ruff` and `mypy --strict` clean on `evals`.

## Phase 2: Graders and metrics

**Goal:** the five code graders and all metric definitions exist as pure, typed functions with exact-expectation tests, using no network and no database.

**Covers:** docs/evaluation.md graders and metrics; AC-2, AC-3, AC-4.

**Steps:**

5. **Graders** - Implement the five code graders: evidence reference exists, value matches the text (reusing the RF-07 amount normalization), facts and hypotheses kept separate, conflict detected, and retrieved ids versus labelled ids with the isolation check (spec Section 1, metric definitions).
6. **Metrics** - Implement Intent Accuracy, Fact Extraction Accuracy, Evidence Groundedness, Unsupported Inference Rate, Conflict Detection, Recall and Precision at K, per-case pass rate, pass^k, the split aggregation and the flow metrics over events, with `null` for empty denominators (spec Section 1).

**Done when:** `api/tests/test_eval_graders.py` and `api/tests/test_eval_metrics.py` (spec Section 7, AC-2, AC-3, AC-4, and the flow metrics test of AC-8) pass, with `ruff` and `mypy --strict` clean.

## Phase 3: Runners, report and CLI

**Goal:** `make evals` runs both suites in fake mode without a key, writes the JSON and Markdown reports, enforces the real-mode safety rules and the cost cap, and the two hand-offs with RF-07 and RF-06 are proven.

**Covers:** AC-5, AC-6, AC-7, AC-8, AC-9, AC-10 (fake part), AC-11, AC-12.

**Steps:**

7. **Case-driven doubles** - Create the fake MCP, fake RAG, in-memory session repository and the recording LLM wrapper that let the real `ContextWorker` run on a case with no change to `app/` (spec Section 1, Requirements).
8. **Cost guard** - Implement the cap enforced before each model call, the hard maximum, the abort on unknown cost and the partial-report path (spec Section 1, Real mode; Section 3).
9. **Analyzer runner** - Run the worker k times per case, collect raw attempt-1 outputs, the saved state and the events, apply the graders, handle harness errors, and aggregate per split (AC-5, AC-6).
10. **RAG runner** - Run the real `RagService` over the seed corpus per case, apply the retrieval grader and the isolation check, and report `skipped` with a reason when the stack is unavailable (AC-7).
11. **Report writer** - Write the JSON and Markdown reports with model, prompt version, dataset version, k, mode, commit, cost, splits and the deferred metrics, with the baseline rules and no content or key in the output (spec Section 5; AC-8, AC-9).
12. **CLI, Makefile and housekeeping** - Add the CLI with the real-mode gate and exit codes, replace the `evals` target, extend `lint` and the quality test to `evals`, ignore generated reports except the baseline, and update docs/evaluation.md (AC-10, AC-11, AC-12).
13. **Integration tests** - Add the runner, cost guard, real-mode configuration, report, CLI and RAG tests of spec Section 7, including the two hand-off tests.

**Done when:** `api/tests/test_eval_runner_fake.py`, `test_eval_cost_guard.py`, `test_eval_real_mode_config.py`, `test_eval_report.py`, `test_eval_cli.py`, `test_eval_rag.py` (integration) and `api/tests/test_quality.py` pass (spec Section 7, AC-5 to AC-12), `make test` and `make lint` are green, and `make evals` runs end to end in fake mode.

## Phase 4: Live check and baseline

**Goal:** the harness has been run once against a real model within the cap, and the baseline report is stored as evidence.

**Covers:** AC-13 and the live half of AC-10.

**Steps:**

14. **Live check test** - Add the `live`-marked test that runs the Analyzer suite against the real model with the cap, the minimal assertions and the evidence of spec Section 7; it is skipped without the owner's opt-in.
15. **Baseline and evidence** - After the owner's approval, run the baseline (`--llm real --k 3 --baseline`), commit `evals/reports/baseline.json` and `baseline.md`, and write the live evidence file with model, cost against the cap and the metric table; no key and no targets are written.

**Done when:** `api/tests/test_baseline_live.py::test_live_analyzer_eval_within_cap` passes with the owner's approval (spec Section 7, AC-13), and `docs/features/RF-12-evals/evidence/live-evals.md` and the baseline files exist. Without the approval, the phase stops and the expected status is `not verified against a real provider`.
