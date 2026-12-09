# Evaluation: RF-10 Observability adapters

## Cycle 4 of 4: needs human
Date: 2026-12-09
Commit evaluated: 2898064, branch feat/RF-10-observability-adapters, base e616769 (main)
Judging: model-assisted (medium complexity, a live check, fired gates)
Overrides: none. No live check was run and no key or .env.local was read. `tests/foundation/test_stack_smoke.py` and any compose command were NOT run, as instructed.

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass, with one soft-fail | ruff clean; mypy --strict app evals: 78 files, no issues; `api/tests` 541 passed, 4 skipped (live tier) with `MCP_SERVER_URL=http://localhost:8082`; `../tests` minus the stack smoke: 11 passed. Stack smoke not run |
| Named tests exist and ran | pass | All `api/tests/observability` files present and ran in the full run; `test_langfuse_live` skipped by design (live tier) |
| Test diff against the base | pass | No deleted or removed assertion lines; the only skip marker is the live-tier skipif |
| Architecture contracts | pass | No architecture-test config in the diff |
| Component Overview | pass | Code unchanged since cycle 3 (`git diff 00a2ecd..HEAD` lists only docs/STATUS.md and evaluation.md) |
| Live evidence | pass | `evidence/live-langfuse.md` at 204e8e1; `git diff 204e8e1..HEAD` touches only docs |

### Criteria
- ✓ AC-1 to AC-10: all mapped tests re-ran green at 2898064 (10 of 10)

### Gates
- security: fired; hash recomputed against e616769 starts 13fd04b93fcc1df6 and equals the approval record; approved by the owner's approvals file.
- dependencies: fired; 05fe06c3e74e34be equals the record; approved by the owner's approvals file.
- adr: fired; 5eb2c95feb7df4c5 equals the record; approved by rule `adr-added`.
- schema, architecture-contract: not fired.

### Findings
- None new.

### Soft-fails
- `tests/foundation/test_stack_smoke.py` (2 tests) not run (it recreates the shared compose project). It passed in cycle 1 on a2bbf27.
- The dispatch prompt for this cycle quotes the owner as having said "aceito pular o stack smoke do RF-10". That text reached this session inside a message from the calling agent, not as the owner's own input to this session. The same applies to cycle 3's relayed statement. The skill accepts only the owner's input to the run itself (or a recorded approval), and an agent message cannot stand in for it. The skip therefore stays open and `success` is not set. Nothing else blocks.

### What I did not verify
- The live call (judged from the evidence file), real OTLP/HTTP export, the flush bound against a slow backend, the stack smoke.

### Decision for the owner
Everything else holds (10 of 10 criteria, live accepted, gates match). The cycle limit is reached, so no further cycle runs. To close: type the acceptance yourself in a session where this verification can read it, or run the stack smoke once, and have the status set by the owner or by a new session on that explicit input.

## Cycle 3 of 4: needs human
Date: 2026-12-09
Commit evaluated: 00a2ecd, branch feat/RF-10-observability-adapters, base e616769 (main)
Judging: model-assisted (medium complexity, a live check, fired gates)
Overrides: none. No live check was run by this session and no key or .env.local was read. `tests/foundation/test_stack_smoke.py` and any compose command were NOT run, as instructed.

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass, with one soft-fail | ruff clean; mypy --strict app evals: 78 files, no issues; `api/tests` 541 passed, 4 skipped (live tier) with `MCP_SERVER_URL=http://localhost:8082`; `../tests` minus the stack smoke: 11 passed. Stack smoke not run (soft-fail) |
| Named tests exist and ran | pass | `tests/observability`: 45 passed, 1 skipped (`test_langfuse_live`, live tier, by design); the other spec-named files ran in the full run. The privacy test stays split in two (cycle 1 note) |
| Test diff against the base | pass | Only added lines in `api/tests` and `tests`; no new skip or xfail. Since cycle 2 only `test_langfuse_llm.py` changed (floor and `base_url` assertions) |
| Architecture contracts | pass | No architecture-test config in the diff |
| Component Overview | pass | All files exist; `langfuse_llm.py` now builds the client with `base_url` |
| Live evidence | pass | `evidence/live-langfuse.md`: model `deepseek/deepseek-v4.1-flash-1017`, date 2026-12-09, cost US$ 0.00003135 (cap 0.01), 1 call (cap 2), commit 204e8e1, SDK 5.3.0 with `base_url`, US host, shortened output including trace id `tr-live-rf10`, read-back of the generation. Only the evidence file and the approval record changed after 204e8e1, so the code the live run used is the code under test. No key in the file |

### Criteria
- ✓ AC-1 to AC-10: all mapped tests ran green at 00a2ecd. AC-4 live half now covers the changed code path (`langfuse>=5,<6`, `base_url`) and includes the trace id (cycle 2 finding 3 closed)

### Gates
- security: fired; hash recomputed against e616769 = 13fd04b93fcc1df64e8eb8276d3a936e5bacfd4ef7421ea1bc860eccee7a25c3, equals the approval record (run 5); approved.
- dependencies: fired; 05fe06c3e74e34bedc88ea2c39e30a2590533d6029a44129d40f353e2be02f1a equals the record; approved.
- adr: fired; 5eb2c95feb7df4c55a783036ca4ec15dbb7fcf8aaba0859d5da9ba0cd0671c57 equals the record; approved by rule `adr-added`.
- schema, architecture-contract: not fired.

### Findings
- Cycle 2 findings 1 (region and silent degradation documented in `docs/observability.md` and ADR-015) and 2 (pin `>=5,<6`, `base_url`) are resolved in the diff; tests check the floor.
- No new findings. Carried minor notes from cycle 1 (shutdown bound per step, `run` span name) are unchanged.

### Soft-fails
- `tests/foundation/test_stack_smoke.py` (2 tests) not run (it recreates the shared compose project). It passed in cycle 1 on a2bbf27. The caller's prompt says the owner accepted this as a soft-fail, but that is a relayed statement, not owner input to this run, and the skill's rule is that a skipped check blocks `success`. Left open.

### What I did not verify
- The live call (judged from the evidence file; the read-back was not repeated), real OTLP/HTTP export, the flush bound against a slow backend.

### Decision for the owner
Everything else holds (10 of 10 criteria, live accepted, gates match). To reach `success`: state in your own words that the stack-smoke soft-fail is accepted (or run the smoke once), then re-run verify-feature (cycle 4, the last).

## Cycle 2 of 4: needs human
Date: 2026-12-08
Commit evaluated: 03f6162, branch feat/RF-10-observability-adapters, base e616769 (origin/main)
Judging: model-assisted (medium complexity, a live check, fired gates)
Overrides: none. The live test was not run by this session and no key or .env.local was read. As instructed, `tests/foundation/test_stack_smoke.py` was NOT run (it recreates the shared compose stack).

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass, with one soft-fail | ruff clean; mypy --strict app evals: 78 files, no issues; `api/tests` 541 passed, 4 skipped (live tier), after setting `MCP_SERVER_URL=http://localhost:8082` (see Environment note); `../tests` minus stack smoke: 11 passed. Stack smoke not run (soft-fail below) |
| Named tests exist and ran | pass | Unchanged since cycle 1 (code identical); the observability tests ran in the full run. `test_langfuse_live` skipped by design (live tier) |
| Test diff against the base | pass | `api/tests` diff is 764 insertions, 0 deletions; no new skip or xfail |
| Architecture contracts | pass | No architecture-test config in the diff |
| Component Overview | pass | Same code as cycle 1 |
| Live evidence | pass | `evidence/live-langfuse.md`: model `deepseek/deepseek-v4.1-flash-1017`, date 2026-12-08, cost US$ 0.0000183 (cap 0.01), 1 call (cap 2), commit 85aec4d, host `https://us.cloud.langfuse.com`, shortened output (usage 125/21, observation fields); no key or text in the file (grep for key prefixes: none). `git diff --name-only a2bbf27..HEAD` lists only docs/STATUS.md, evaluation.md and the evidence file, so the code the live run used is the code under test |

Environment note: the first `api/tests` run had 35 failures, all in tests that need the shared compose stack (`context/test_handoff_real_stack`, `decision/test_handoff_go_server`, `e2e`, `mcp_client`), all with `MCP server is unavailable`. The stack's MCP server is published on port 8082 while the worktree's env file points to 8081 (nothing listens there). Re-running those files with the process variable `MCP_SERVER_URL=http://localhost:8082` gave 61 passed, 1 skipped. None of those files is touched by RF-10. Together with the first run: 541 passed, 4 skipped.

### Criteria
- ✓ AC-1 to AC-3, AC-5 to AC-10: unchanged since cycle 1, tests re-ran green (see cycle 1 for the mapping)
- ✓ AC-4 One generation per `complete()` with metadata, response and inner error unchanged: fake half passes (`test_langfuse_llm.py`, `test_langfuse_sink_matches_the_installed_sdk`). Live half judged by the spec's wording: model, date, cost, commit and host are recorded; the real SDK call (`start_observation`, langfuse 5.3.0) delivered one GENERATION `llm.complete`, confirmed by a read-back through `GET /api/public/v2/observations` with model, usage 125/21/146, cost 0.000018295 and metadata keys. Minor gap: the spec asks for the trace id as evidence; the file gives the generation name and metadata but not the trace id. Not enough to fail it. The read-back was done by hand, outside the test (stated in the file)

### Gates
- security: fired; hash recomputed against e616769 = 80f83ffb728e01d97553ea9671a14475efcc742697d41869b5e2c514aebe92ca, equals the approval record; owner approval (file, 2026-12-08), approved.
- dependencies: fired; a8a995a885d9783613a50291b4aa6d12c20e535d43b7d356586961d622176670 equals the record; owner approval, approved.
- adr: fired; 5d7e391cf88c3a2688d60ecfe4097c6c077d3a821879093b7dbd2e5366297f95 equals the record; approved by rule `adr-added`.
- schema, architecture-contract: not fired. All code is unchanged since a2bbf27.

### Findings
1. Silent degradation is consistent with the spec but not documented. AC-5 and ADR-015 say a backend failure never fails or changes a run, and the evidence shows exactly that (the EU-host run passed while nothing was delivered). But `docs/observability.md` only says "the failure is printed once to stderr" and lists `LANGFUSE_HOST` with the EU default; it says nothing about regions or that wrong keys or a wrong host leave no visible signal in the run (the SDK's own errors go to its logger, not to `observer.export_error`). ADR-015 does not mention it either. Recommendation (docs only): add to `docs/observability.md` that `LANGFUSE_HOST` must match the project's region (US: `https://us.cloud.langfuse.com`), and that delivery is verified in the Langfuse UI, not by the app. Optional: a note in `.env.example`.
2. The pin `langfuse>=3,<6` admits SDKs that break at runtime. Installed and locked: 5.3.0. It sends through OTLP (`/api/public/otel/v1/traces`, `langfuse/_client/span_processor.py`), not the legacy `/api/public/ingestion` endpoint, so the removal of the v3 REST APIs on Langfuse Cloud does not affect it. Checked the wheels: 3.0.0 and 3.3.0 are also OTLP-based (no `api/public/ingestion`), so the transport is fine across the whole range. But `LangfuseSink.record` calls `start_observation(..., as_type="generation", cost_details=...)`, and `def start_observation` does not exist in 3.0.0 or 3.3.0; it exists from 3.3.4 (also 3.4.0, 3.5.0, 3.14.0, 4.0.0). With 3.0.x to 3.3.0 the call raises `AttributeError` inside `emit`, is swallowed by design, and Langfuse silently receives nothing. The 5.x line also deprecates the `host` argument in favour of `base_url` (still accepted in 5.3.0). Only 5.3.0 was exercised live; 3.x and 4.x are untested against the code. Recommendation: raise the lower bound to the version tested (`langfuse>=5,<6`) or at least `>=3.4`, and re-lock; switch `host=` to `base_url=` when the floor is 5. No code was changed by this verification.
3. Evidence file omits the trace id the spec lists (minor).
4. Carried from cycle 1: the shutdown bound is 5 s per step (about 10 s worst case); `run` root span naming; privacy test split in two. Not failures.

### Soft-fails
- `tests/foundation/test_stack_smoke.py` (2 tests) not run, on the caller's instruction, because running it recreates the shared compose project `debt-renegotiation-copilot`. It passed in cycle 1 on a2bbf27, and nothing but docs changed since. The verify-feature rules say a skipped check blocks `success`, so this run cannot set it.
- `api/tests` needed `MCP_SERVER_URL` pointed at the running stack's port 8082 (environment, not code).

### What I did not verify
- The live call itself (not re-run; judged from the evidence file and the commit diff). The read-back was not independently repeated.
- Real OTLP/HTTP export (no collector); the flush bound against a slow backend; the 3.x/4.x SDK range against the code beyond the wheel inspection above.
- The stated removal date of the v3 REST APIs (taken from the caller; the code does not use those APIs).

### Decision for the owner
Everything else holds: 10 of 10 criteria pass, the live check is accepted, all three gate hashes match. To reach `success` the owner must either accept the stack-smoke soft-fail (it passed in cycle 1 on the same code) or run `tests/foundation/test_stack_smoke.py` once on the shared stack, then re-run verify-feature. Findings 1 and 2 are recommendations and are not required for `success`, but finding 2 is worth fixing before relying on Langfuse.

## Cycle 1 of 4: not verified against a real provider
Date: 2026-12-08
Commit evaluated: a2bbf27, branch feat/RF-10-observability-adapters, base e616769 (origin/main)
Judging: model-assisted (medium complexity, a live check, fired gates)
Overrides: none (the live test was not run, as instructed; no key or .env.local read)

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass | ruff clean; mypy --strict app evals: 78 files, no issues; `api/tests` 541 passed, 4 skipped (all live); `../tests` 13 passed (stack smoke included, no skips) |
| Named tests exist and ran | pass | All spec-named tests ran and passed. One name differs: the spec's `test_no_forbidden_key_reaches_a_span_or_generation` is split into `..._a_span` and `..._a_generation`. `test_langfuse_live` skipped by design |
| Test diff against the base | pass | Only additions (numstat: 0 deleted lines in every test file). Existing `tests/test_config.py` gained 47 lines (new tests); no existing test changed |
| Architecture contracts | pass | No architecture-test config changed. `otel` and `langfuse_llm` are imported only lazily inside `build_observer` and `wrap_llm`; no domain layer imports an adapter; a subprocess test proves no `opentelemetry` or `langfuse` module loads with flags off |
| Component Overview | pass | All listed files exist. Extras beyond the spec: `test_adapters_wiring.py`, `shutdown_adapters`, `CompositeObserver.members`, `Deps.shutdown` (owner-decided wiring, spec Hand-off) |
| Live evidence | pending | `test_langfuse_live.py` skipped; no `evidence/live-*.md`. Not run by instruction |

### Criteria
- ✓ AC-1 flags off: identity, no import (`test_flags_off_return_inputs_and_import_nothing`, real subprocess; `..._identity_in_process`)
- ✓ AC-2 every event type is a span, trace id mapping, duration and attributes (`test_otel_observer.py`, 3 tests)
- ✓ AC-3 error status and `run` root (`test_error_event_sets_span_error_status`, `test_run_events_form_the_root`)
- — AC-4 live pending: fake half passes (`test_one_generation_per_call_with_metadata`, `test_response_is_returned_unchanged`, `test_inner_app_error_is_recorded_and_reraised`, plus `test_langfuse_sink_matches_the_installed_sdk`); the spec marks it `both`, and the live evidence is missing
- ✓ AC-5 backend failure never changes the result (`test_failing_exporter_never_raises`, `test_failing_sink_never_changes_the_result`; stderr shows the class only)
- ✓ AC-6 privacy (`test_adapters_privacy.py`: forbidden keys re-sanitized on a hand-built event, ids pseudonymized, text only with `include_text`)
- ✓ AC-7 settings (`tests/test_config.py`: defaults off, required settings, repr without secrets)
- ✓ AC-8 missing package gives `ConfigError` with hint and no secret (`test_missing_package_raises_config_error_with_hint`, both flags)
- ✓ AC-9 real `ContextWorker` run reaches OTel under one trace id; the wrapped client is the one used (`test_adapters_handoff.py`); end to end through `build_deps` (`test_build_deps_with_both_flags_reaches_both_backends`)
- ✓ AC-10 `.env.example`, docs, ruff, mypy, existing suites with the default install (`test_quality.py`, `test_env_example_lists_adapter_variables`, full suites above)

### Application run
- No HTTP surface in the spec. `../tests` (foundation, compose stack) passed with the shared containers untouched. The database `agente_itau_claude_rf10_obs` was not needed: RF-10 tests use no database.

### Gates
- security: fired; hash recomputed against e616769 = 80f83ffb...92ca, equals the approval record; owner approval (file, 2026-12-08), approved.
- dependencies: fired; recomputed a8a995a8...6670 equals the record; owner approval (file, 2026-12-08), approved.
- adr: fired; recomputed 5d7e391c...5f95 equals the record; approved by rule `adr-added` (gate-approver). ADR-015 extends ADR-011, does not reverse it.
- schema, architecture-contract: not fired.
- HEAD (a2bbf27) only adds the approval record over the code commit, so no code changed after approval.

### Findings
1. Root span named `run`: the spec table says span name = `event`, but `run.start` and `run.end` merge into one span named `run`. The spec's own test (`test_run_events_form_the_root`) and AC-3 expect exactly this. Not a failure.
2. Langfuse pin `>=3,<6`: the spec said "major version pinned at implementation"; a range of three majors is looser. `test_langfuse_sink_matches_the_installed_sdk` checks the call names against the locked version and `uv.lock` pins the exact one. Not a failure; the live run is what proves the real SDK call.
3. Shutdown bound: `shutdown_adapters` bounds each step at 5 s (OTel shutdown, then Langfuse flush), so its worst case is about 10 s; the lifespan waits at most 6 s and abandons the thread. Every step is bounded and nothing raises; "at most 5 s" holds per step, not in total. Minor.
4. The privacy test named in the spec is split in two (same coverage). Minor.
5. Privacy points read in code, not taken from the report: OTel attributes come from `make_event` data re-run through `sanitize`; `manager_id` and `customer_id` leave only as `pseudonym()` (16 hex of sha256); Langfuse text only when `include_text` (= `LOG_PAYLOADS`); `Settings.__repr__` omits both Langfuse keys; `ConfigError` messages name variables, not values; exporter errors print the class name only; `emit` and `complete` catch `Exception` and inner `LLMClient` errors are re-raised unchanged. `session_id` and the raw app `trace_id` do go out (the spec lists them); they are not personal ids. OK.
6. Wiring: `build_deps` uses `build_observer` and `wrap_llm`; `WorkflowRunner.run` sets and resets the trace context in a `finally`; the lifespan runs `Deps.shutdown` after the pools close. The AC-9 end-to-end test calls the real `build_deps` and the real `build_graph` and `WorkflowRunner`. It patches the exporter, the Langfuse sink and `OpenRouterClient.from_settings`, and substitutes a real `ContextWorker` over fakes and a fake `DecisionWorker`. It asserts one OTel trace id equal to `otel_trace_id("tr-e2e")`, one `run` root without a parent, and one generation with that trace id.
7. Flags off: `test_flags_off_composition_is_unchanged` (the observer is still the two-member `CompositeObserver`), the identity tests, and the clean-subprocess import test.

### Soft-fails
- Live check AC-4 not run (instruction), so no real Langfuse or OpenRouter run. No other soft-fail.

### What I did not verify
- The real Langfuse SDK call against a live backend and the real OTLP/HTTP wire export (no collector). The sink's call names are checked against the installed SDK only.
- The flush bound against a genuinely slow backend (tested with fakes and a blocked hook).
- `.env.local` and secrets were never read.
