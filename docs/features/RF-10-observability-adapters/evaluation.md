# Evaluation: RF-10 Observability adapters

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
