# Evaluation: RF-07 Context Intelligence Worker

## Cycle 2 of 4: success
Date: 2026-12-07
Commit evaluated: 6e55358, branch feat/RF-07-context-worker, base 89b3912
Judging: model-assisted (complex feature, a live check, fired gates)
Overrides: none. I did not run the live check and did not read any key; I judged the owner's committed evidence.

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass | `ruff check app tests` clean; `mypy --strict app` clean (49 files); `api/tests`: 316 passed, 1 skipped (the live test, opt-in), exit 0; `../tests`: 11 passed. Run serially; uv is not installed here, so a throwaway venv was built from pyproject.toml |
| Named tests exist and ran | pass | No code or test file changed since cycle 1 (see staleness check); same 316 passed, the only skip is the live-tier test |
| Test diff against the base | pass | No test file changed since cycle 1 |
| Architecture contracts | pass | Not touched |
| Component Overview | pass | No code change since 9137506 |
| Live evidence | pass | evidence/live-analyzer.md: model `deepseek/deepseek-v4.1-flash-1017`, date 2026-12-07, cost US$ 0.00032496 (cap US$ 0.05), commit 3cbe192, 1 passed, shortened output present, no key or token string (grep for sk-, Bearer, api_key found nothing) |

Staleness check: `git diff --name-only 3cbe192..HEAD` lists only the evidence file. Since 9137506 (cycle 1) only STATUS.md, evaluation.md, the gate record and the evidence file changed, so the analyzer, prompt, guardrails and adapter are the code the live run exercised.

### Criteria
- ✓ AC-1 to AC-3 (unchanged, tests pass)
- ✓ AC-4 LLM port and adapters (fake tests pass; live: OpenRouter adapter answered in `json_schema` mode, tokens 1040/176)
- ✓ AC-5 output guardrails and retry (fake tests assert each rejection code; live: guardrails accepted the real model output)
- ✓ AC-6 scenario 1 facts (fake and real-stack tests pass; live: monthly_payment_capacity = 120000 integer cents, intent REDUCE_INSTALLMENT)
- ✓ AC-7 to AC-14 (unchanged, tests pass)
- ✓ AC-15 Analyzer with the real model (live test passed once: valid AnalysisOutput, value found in text, tokens reported, cost above zero and within cap, no exact text asserted)
- ✓ AC-16 settings and quality (ruff, mypy --strict, test_config.py, test_quality.py)

### Application run
- No HTTP route, page, migration or CLI in RF-07 (verification script not applicable). Same as cycle 1.

### Gates
- security: fired; approved by the owner on 2026-12-07 (gate record run 2). Recomputed hash over the recorded paths equals 1ef107ec...0714.
- dependencies: fired; approved by the owner on 2026-12-07 (gate record run 2). Recomputed hash equals d2e50726...335f.
- schema, adr, architecture-contract: not fired.

### Findings
None.

### Soft-fails
None.

### What I did not verify
- I did not re-run the live check; the evidence is the owner's run, checked for fields, staleness and absence of a key. It proves one input, not the other three analyzer scenarios (fake tests only).
- Extraction quality over many cases (RF-12 evals); the RF-07 to RF-08 hand-off (RF-09).
- Go suite, `test_stack_smoke.py`, `test_db_schema.py`: no Go, migration, seed or compose change in the diff.

## Cycle 1 of 4: not verified against a real provider
Date: 2026-12-07
Commit evaluated: 9137506, branch feat/RF-07-context-worker, base 89b3912
Judging: model-assisted (complex feature, a live check, fired gates)
Overrides: none. The owner did not approve a live run: the live check was not run, no key was read, `LIVE_APPROVED` was not set.

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass | `ruff check app tests` clean; `mypy --strict app` clean (49 files); `api/tests`: 316 passed, 1 skipped (the live test), exit 0, including the hand-off tests against the real Go server, Postgres and RAG; `tests/foundation/test_repo_hygiene.py`: 4 passed. Go suite, `test_stack_smoke.py` and `test_db_schema.py` not run (no Go, migration, seed or compose change in the diff) |
| Named tests exist and ran | pass | 78 file and function names from the spec's Testing Strategy matched against a verbose run: all found, none failed, none deselected. Only skipped test is `test_analyzer_live.py::test_analyzer_real_model_returns_valid_output` (live tier) |
| Test diff against the base | pass | Only tests added; the one modified test file (`api/tests/test_config.py`) has no removed lines. The only skip marker is the live opt-in `skipif` |
| Architecture contracts | pass | No architecture-test configuration changed; the architecture and quality tests pass |
| Component Overview | pass | Every file of the spec's Component Overview exists |
| Live evidence | pending | `no evidence`: no `evidence/live-*.md` in the feature folder |

### Criteria
- ✓ AC-1 steps 1 to 4 (test_builder.py, test_worker.py::test_steps_run_in_order, ::test_only_context_tool_is_called)
- ✓ AC-2 validator counts and event (test_validator.py)
- ✓ AC-3 input guardrails (test_guardrails_input.py)
- — AC-4 LLM port and adapters (unknown: live pending, no evidence. The fake parts pass: test_openrouter_client.py with MockTransport, test_fake_client.py, test_config.py)
- — AC-5 output guardrails and retry (unknown: live pending, no evidence. The fake parts pass: test_guardrails_output.py asserts codes and counts for each rejection, test_worker.py retry and fallback tests)
- — AC-6 scenario 1 facts (unknown: live pending, no evidence. The fake parts pass: test_consolidate.py, test_handoff_real_stack.py::test_scenario1_facts_extracted_cus001)
- ✓ AC-7 scenario 2 capacity gap (test_consolidate.py, test_handoff_real_stack.py::test_scenario2_capacity_gap_cus002)
- ✓ AC-8 scenario 3 income conflict (test_consolidate.py, test_handoff_real_stack.py::test_scenario3_income_conflict_cus003; compared with the real tool result)
- ✓ AC-9 scenario 6 malicious doc-004 (test_worker.py::test_malicious_chunk_never_reaches_the_llm_request, test_handoff_real_stack.py::test_scenario6_...; the real search returned doc-004, the LLM request does not contain it)
- ✓ AC-10 lock, conflict, mismatch, concurrency (test_worker.py, test_handoff_real_stack.py::test_concurrent_runs_one_wins_one_conflicts)
- ✓ AC-11 failures keep the last valid state (test_worker.py, test_handoff_real_stack.py::test_unlinked_manager_keeps_state_and_never_calls_llm; real NOT_AUTHORIZED from Go)
- ✓ AC-12 events, privacy, metrics (test_events.py)
- ✓ AC-13 RF-08 fact conventions, provider side (test_fact_conventions.py)
- ✓ AC-14 hand-off with the real stack (test_handoff_real_stack.py, 6 tests passed)
- — AC-15 Analyzer with the real model (live pending: the fake part passes in test_analyzer.py; test_analyzer_live.py exists and is skipped)
- ✓ AC-16 settings and quality (test_config.py, test_quality.py; ruff and mypy --strict run directly)

### Application run
- No HTTP route, page, migration or CLI in RF-07 (spec Section 7: verification script not applicable). The compose stack was up (api, mcp-server, postgres, web healthy) and the hand-off tests exercised the real Go MCP server, Postgres and RAG with the fake LLM.

### Gates
- security: fired; approved by the owner on 2026-12-07 (gate-approval.md run 2). The diff hash recomputed now equals the recorded one (1ef107ec...0714).
- dependencies: fired; approved by the owner on 2026-12-07 (gate-approval.md run 2). Recomputed hash equals the recorded one (d2e50726...335f).
- schema, adr, architecture-contract: not fired.

### Findings
None.

### Soft-fails
- Live check not run (no owner approval for a live run). It is `live pending`, not a soft-fail of the app run.

### What I did not verify
- The Analyzer, the OpenRouter adapter and the prompt against a real model (AC-4, AC-5, AC-6, AC-15): only the fake side.
- Go suite, `test_stack_smoke.py`, `test_db_schema.py`: the diff has no Go, migration, seed or compose change.
- `ruff format --check` reports 66 files; the Makefile lint command is `ruff check` plus `mypy --strict`, so formatting was not treated as a check.
- Extraction quality over many cases and the meaning of numbers in the text (RF-12 evals); the RF-07 to RF-08 hand-off (RF-09).
