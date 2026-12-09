# Evaluation: RF-16 Langfuse step-level tracing (optional)

## Cycle 2 of 4: needs human
Date: 2026-12-09
Commit evaluated: 07d1777, branch feat/RF-16-langfuse-step-tracing, base 879bdbc
Judging: model-assisted (live check and gates)
Overrides: none

Changes since cycle 1: commit 128b308 (gate-approval, evaluation, STATUS: documents only) and 07d1777 (strengthened assertion in `test_adapters_wiring.py` plus `evidence/live-trace.md`).

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Lint and typecheck | pass | `ruff check app tests evals` clean; `mypy --strict app evals` clean (83 files) |
| Full suite | pass with soft-fail | `pytest tests` in api: 561 passed, 6 skipped, 67 errors (same `.env.local` / stack errors as cycle 1 and as main 879bdbc); `pytest ../tests`: 9 passed, 7 skipped. Total 570 passed, 13 skipped. `tests/observability` + `tests/workflow`: 100 passed, 2 skipped. Clean-main baseline not redone (counts identical to cycle 1) |
| Edited wiring test | pass | `test_adapters_wiring.py`: 8 passed. The diff 128b308..07d1777 replaces `"SYS" not in str(gen.input)` with `set(gen.input) == {"provider", "model"}` (payloads off). Not a loosening: it closes cycle 1 Finding 1 |
| Application code unchanged | pass | `git diff --name-only ec30b66..07d1777` outside `docs/` lists only `api/tests/observability/test_adapters_wiring.py`; `ec30b66..128b308` is documents only |
| Live evidence | pass | See below |

### Live evidence (AC-12)
`evidence/live-trace.md` has model (none, replay through the real `LangfuseTraceSink`), date 2026-12-09, cost US$ 0, commit (128b308; application code is that of ec30b66, confirmed by git above), command, and shortened output (trace id, session, scores, tree). The tree lists every observation of `EXPECTED_PARENTS` in `live_trace_check.py` with the expected parent, plus extra observations the check does not require. The three scores `analysis_accepted`, `readiness_status`, `tool_success` equal `SCORES`. No key is printed. Accepted as evidence; I did not run the check and did not call Langfuse. Limit: it is the owner's own report in a file, not independently reproduced.

### Criteria
- ✓ AC-1 to AC-11 unchanged from cycle 1 (tests re-run, same results)
- ✓ AC-12 live evidence accepted (above)

### Gates
- security: approved by the owner. Recomputed `git diff 879bdbc..HEAD -- <11 recorded paths> | sha256sum` = `cd836cbee1834a3eaed147c2f5af3516f016fa03d86bc9c4af7a241ae199c342`; the owner's approval line for RF-16 (read with the Read tool) matches.
- adr: approved by the gate-approver (rule adr-added). Recomputed hash `32814942660c08d783afdb1a7179a4035c213c9b20b9035fefe39b04e3062651` equals the record.
- schema, dependencies, architecture-contract: not fired.

### Findings
- Cycle 1 Finding 1 (weak assertion): closed.
- No new finding.

### Soft-fails
- The 67 api tests and 7 root tests that need `.env.local` and the compose stack cannot run here, and the changed `McpClient._call` / `RagService.search` hooks were not seen against the real stack by me. `gh pr checks 43` shows `stack` and `web` as pass (plus CodeQL, analyze go/js-ts/python, secrets), PR head 07d1777. I did not read the CI logs, so I did not confirm that the `stack` job runs those 67 tests.

### Who closes what
- Owner: to set `success`, say 'marque o RF-16 como success com base no CI' (CI green on 07d1777). Nothing else is open.

### What I did not verify
- That the CI `stack` job executes the 67 errored tests (logs not read).
- The live check was not reproduced by me; Langfuse UI panels not seen.


## Cycle 1 of 4: not verified against a real provider
Date: 2026-12-09
Commit evaluated: 7d7680a, branch feat/RF-16-langfuse-step-tracing, base 879bdbc (main; merge-base equals it)
Judging: model-assisted (a live check exists and gates fired)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass with soft-fail | `ruff check app tests evals` clean; `mypy --strict app evals` clean (83 files). `pytest tests` in api, 4 full runs: 561 passed, 6 skipped, 67 errors each time, zero FAILED. `pytest ../tests`: 9 passed, 7 skipped (`.env.local` absent). 561 + 9 = 570 passed, 6 + 7 = 13 skipped, as the implementer said. The 67 errors are all fixtures that fail with "`.env.local` not found" (decision, e2e, mcp_client, rag, session, context real stack, test_eval_rag) |
| Baseline of the 67 errors | pass | Temporary worktree of main 879bdbc (own `uv sync --frozen`, no link to this checkout): 515 passed, 5 skipped, 67 errors; `diff` of the sorted ERROR test ids against this branch is identical. So the errors are pre-existing. The worktree was clean, detached at 879bdbc with no unique commit, and was removed with plain `git worktree remove` (no `--force`). Note: the implementer's "baseline 542 passed" does not reproduce (I get 515 + 9 = 524); the branch adds 46 passing tests (570 - 524), not 28 |
| Named tests exist and ran | pass | All 32 test names of the Testing Strategy exist in the stated files and PASSED in a verbose run (95 passed, 1 skipped for the 11 files involved, which include `test_debug.py`, `test_eval_langfuse_sync.py`, `test_eval_langfuse_cli.py`). The only skip is `test_live_trace_tree_in_langfuse` (documented live-tier skip). Extra: `test_real_sink_builds_retroactive_spans_with_the_installed_sdk` and `test_langfuse_sdk_supports_the_calls_of_the_trace_sink` pass against the installed SDK |
| Test diff against the base | needs a look, judged | No test deleted, no new skip or xfail except the live test. Three existing files changed: `test_adapters_factory.py` and `test_run_events.py` add only; `test_adapters_wiring.py::test_build_deps_with_both_flags_reaches_both_backends` has replaced assertions. See Findings 1 |
| Architecture contracts | pass | No architecture test config in the diff; the file-size test passes in the suite |
| Component Overview | pass | All files of the table exist (4 new modules, 5 modified app files, 5 new test files plus `trace_support.py`, ADR-019, observability.md, STATUS). Extra files not in the table: `live_trace_check.py`, `trace_replay.py`, `fixtures/turn_events.json` (support for the live check) |
| Live evidence | pending | No `evidence/live-*.md` under the feature folder. Not run (instructed; only the owner can run it) |
| Manifests unchanged | pass | `git diff 879bdbc..HEAD -- api/pyproject.toml api/uv.lock web/package.json db` is empty |

### Criteria
- ✓ AC-1 flag off. `test_flag_off_builds_nothing_and_imports_nothing`, `test_flag_off_returns_inputs_unchanged` (factories return the same objects, also with `LOG_PAYLOADS=true`) and `test_events_identical_with_trace_turns_on_and_off` (event tuples equal with the bag on and off) pass. Code read: `build_observer` returns `base` when no extra, `wrap_llm` returns the client when the flag is off, `WorkflowRunner` creates the bag only when `trace_turns`, composition passes `settings.langfuse_enabled`. The two always-on hooks (`McpClient._call` now wraps `_attempt` in try/finally, `RagService.search` calls `note_step`) are no-ops without a bag. Limit: "byte-identical" is proven on events, not on the HTTP body in a live stack; the MCP `_call` split is a structural change that the existing mcp_client unit tests cover (they pass), the ones against the Go server could not run
- ✓ AC-2 `test_one_trace_per_turn_with_ids_session_and_tags`, `test_root_input_and_output_summaries`
- ✓ AC-3 `test_tree_shape_and_parent_links`, `test_start_is_ts_minus_duration`, `test_containment_tolerance_two_ms`, `test_retry_events_folded_under_the_call`, `test_rules_and_scenarios_from_the_response`
- ✓ AC-4 `test_generation_nested_under_analyzer_per_attempt`, `test_recorder_sink_makes_no_sdk_call`; also `sink.records == []` in the wiring test (no loose generation)
- ✓ AC-5 `test_payloads_off_has_no_text_amounts_or_forbidden_keys` (sentinels for message, prompt, answer, chunk, notes, query, cents; `forbidden_keys_in` empty), `test_ids_are_pseudonymized`, `test_every_observation_has_a_summary`. Builder code: text only under `payloads and gen.input_text is not None`
- ✓ AC-6 `test_payloads_on_adds_sanitized_text` (forbidden keys dropped from MCP request and response, scenario cents, query), `test_chunk_text_never_sent` (`CHUNK-SENTINEL` absent, `ref="doc-1"` kept and `[text omitted]` present), `test_no_key_or_secret_in_any_field` (runs the real runner with sentinel keys in both modes; no key, DSN or chunk sentinel in the turn)
- ✓ AC-7 `test_failed_mcp_call_marks_step_and_root`, `test_llm_error_and_fallback_turn`, `test_node_error_is_traced_and_reraised`
- ✓ AC-8 `test_failing_sink_never_changes_the_response`, `test_builder_error_is_swallowed`, `test_flush_runs_in_background_without_join`, `test_only_one_flush_thread_at_a_time`
- ✓ AC-9 `test_scores_for_each_readiness_status` (all four statuses), `test_tool_success_false_on_any_failed_call`, `test_analysis_accepted_absent_without_analyzer`
- ✓ AC-10 `test_concurrent_turns_do_not_mix`; `tests/http/test_debug.py`, `test_eval_langfuse_sync.py`, `test_eval_langfuse_cli.py` pass unedited (git diff shows them untouched)
- ✓ AC-11 `test_real_workers_turn_reaches_the_sink_with_the_full_tree`, `test_not_ready_turn_has_investigation_and_no_simulation`: real runner, graph and both workers, fake MCP, RAG, sessions, LLM and fake sink; no mock of the observer or event contract
- — AC-12 (live pending: no evidence file; the test is skipped; only the owner can run it). Fake-only proof exists (`test_real_sink_builds_retroactive_spans_with_the_installed_sdk` uses the installed SDK with an in-memory exporter), which does not replace the live check

### Application run
- No HTTP endpoint, page, migration or CLI surface (spec Sections 5 and 6, and Section 7 "Verification script: not applicable"). Nothing was exercised against the stack: the stack and `.env.local` are not available here and the instruction was not to touch the owner's compose containers. No database was created.
- Live check: not run. No Langfuse or model call was made and no key was read.

### Gates
- security: fired. Approved by the owner. I recomputed `git diff 879bdbc..HEAD -- <the 11 recorded paths> | sha256sum` = `cd836cbe...c342`, equal to the hash in `gate-approval.md`, and `~/.claude/owner-approvals/agente-itau__RF-16.txt` (read with the Read tool) holds the line `approved: security cd836cbee1834a3eaed147c2f5af3516f016fa03d86bc9c4af7a241ae199c342 2026-12-09`. HEAD 7d7680a adds only `gate-approval.md` after ec30b66, so the bound diff is unchanged. See Findings 3 about the path set.
- adr: fired (ADR-019 changed; it exists in the base and the diff appends a 7-line implementation note). Approved by the gate-approver under rule `adr-added`; recomputed hash `32814942...2651` equals the recorded one. The header (`Extends: ADR-015, ADR-011`) is unchanged, no "Supersedes", no other ADR touched: it extends and does not reverse.
- schema, dependencies, architecture-contract: not fired (no changed path).

### Findings
1. Changed existing test, judged: `api/tests/observability/test_adapters_wiring.py::test_build_deps_with_both_flags_reaches_both_backends`. The spec and plan said existing tests are not edited; ADR-019 makes the edit unavoidable for this test (with both flags on the generation is no longer a loose record, so `(gen,) = sink.records` cannot hold). Old assertions: `gen.trace_id == "tr-e2e"`, `gen.status == "ok"`, `gen.input_text is None`. New: `sink.records == []`, exactly one turn with `metadata["app_trace_id"] == "tr-e2e"`, one generation with `input["model"]` set, `level is None`, and `"SYS" not in str(gen.input)`. Trace id and ok status are kept in an equivalent form and the check that both backends are reached is stronger. The no-text check is now partly vacuous: I checked that the real `SYSTEM_PROMPT` does not contain the string `"SYS"`, so that assertion would pass even if the prompt text leaked. The guarantee itself is still proven with teeth elsewhere (`test_recorder_sink_makes_no_sdk_call` asserts `generation.input_text is None` through the real `LangfuseLLMClient`; `test_payloads_off_has_no_text_amounts_or_forbidden_keys` uses sentinels; the builder only emits text under `payloads and input_text is not None`). Verdict: not a weakening of the suite's protection, no failure; a low-severity weak assertion and a deviation from the plan's "unedited" rule, recorded for the owner. Fix hint: replace the `"SYS"` line with `gen.input == {"provider": ..., "model": ...}` or an assertion on the real prompt text.
2. Intermittent failure the implementer saw once: not reproduced. 4 full api runs (561 passed, 6 skipped, 67 identical errors, no FAILED each time), 3 extra runs of `tests/observability` plus `tests/workflow` (100 passed, 2 skipped each time), 1 verbose run of the 11 involved files (95 passed, 1 skipped). No test failed intermittently, so none can be named. The suite includes thread and flush tests (`test_flush_runs_in_background_without_join`, `test_only_one_flush_thread_at_a_time`, `test_concurrent_turns_do_not_mix`) that are the plausible candidates if timing matters; run times of the full suite varied from 127 s to 223 s on this machine without a failure. Not closed: absence of reproduction is not proof.
3. Security path set. The hash bound by the gate covers 11 files, including `langfuse_trace.py` (the only code that reads the keys) and the privacy test. It does not cover `api/tests/observability/live_trace_check.py` (reads `LANGFUSE_*` from the environment, prints ids and names only, no key) and `trace_replay.py`. I read the file: it never prints a key or an env file and prints only trace id, session id, names, parents, scores and URL. Judged harmless; mentioned because it handles keys and is outside the bound hash. Doc inconsistency (trivial): `docs/observability.md` says "three one-line hooks" where the spec says four.
4. The implementer's baseline (542 passed) does not match mine (515 + 9 = 524 on main). The 67 errors are identical either way; the discrepancy is in the count of passed tests only.

### Soft-fails
- 67 api tests that need `.env.local`, the Postgres database or the compose stack (real stack hand-offs, RAG, session repository, e2e demo scenarios, Go MCP client tests) errored, and 7 root tests skipped for the same reason. Proven identical on main, none in an RF-16 test, but this branch's changes to `McpClient._call` and `RagService.search` were not seen against the real stack here. CI (stack and db tests) must close this.
- Live check not run, by instruction.

### What I did not verify
- Real delivery to Langfuse US: ingestion of the OTel spans through the SDK `tracer_provider` path, the parent links, `session_id`, `user_id`, the scores and the sampled-remote-parent trick for the trace id. Only the installed SDK with an in-memory exporter was exercised.
- That the Langfuse UI shows Input and Output panels as the spec describes.
- The flag-off HTTP responses and `/debug/runs` against the running stack (only the event tuples and factory identity).
- Cost and latency of `record_turn` on the response path (building the tree and creating spans is synchronous; only the flush is in the background).

### Who closes what
- Owner: run the live check with `LIVE_APPROVED=1` and the Langfuse US keys in the process environment (`docs/observability.md`, "Live check"), save the evidence (model "none", date, cost US$ 0, commit, shortened output) as `docs/features/RF-16-langfuse-step-tracing/evidence/live-trace.md`, then re-run verify-feature. Decide whether Finding 1 needs the stronger assertion.
- CI on the PR: the stack and database tests that errored here.
