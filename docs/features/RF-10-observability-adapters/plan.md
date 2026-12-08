# RF-10. Observability adapters (optional): Implementation Plan

Spec: docs/features/RF-10-observability-adapters/spec.md · Complexity: medium · Phases: 3

## Prerequisites

- Features implemented on `main` (STATUS `success`): RF-05 (`Observer`, events, `InMemoryRunStore`) and RF-07 (`LLMClient`, `llm.call`, `ContextWorker`). The foundation is complete. RF-09 and RF-12 are not needed to implement RF-10, but RF-10 merges after both (wave 5): rebase on `main`, regenerate `api/uv.lock` with `uv lock`, keep both sides in `config.py`, `.env.example` and `pyproject.toml`.
- Work in the worktree `D:/Project/agente-itau-rf10` on branch `feat/RF-10-observability-adapters`. No database or migration is needed; do not touch the database or `.env.local` of another session.
- New dependencies (dependencies gate): `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http`, `langfuse`, in the extra `observability` and in the dev group. The security gate is expected (secrets in config, external egress): it stays with the owner.
- ADR-015 is written in Phase 3 (autonomous: it extends ADR-011).
- Commits: one per phase, English messages in the style of the last commits (`feat(RF-10): phase N ...`), no force-push; the PR is opened only after `verify-feature` sets a final status.
- Live check: `api/tests/observability/test_langfuse_live.py::test_generation_through_the_wrapper_with_a_real_model` needs `OPENROUTER_API_KEY`, `LLM_MODEL`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` and `LIVE_APPROVED=1` in the process environment, the cheapest structured-output model, a cap of 2 calls and US$ 0.01. The plan never runs it: it needs the owner's approval, and it never reads or prints a key.

## Phase 1: Configuration, packaging and factories

**Goal:** the new settings, the optional extra, the trace helpers and the two factories exist, are typed, and prove that with both flags off nothing changes.

**Covers:** RF-10 scope "off by default" (ADR-011); AC-1, AC-7, AC-8, AC-10 (settings and env part).

**Steps:**

1. **Settings** - Add the seven observability settings with validation, fail-fast rules when a flag is on, and keep the secret out of `repr` (spec Section 5).
2. **Packaging** - Add the extra `observability` and the same packages to the dev group, then regenerate the lock file (spec Section 4).
3. **Environment file** - Add the endpoint, service name, host and key variables to the Observability block of `.env.example`, empty or defaulted as in spec Section 5.
4. **Trace context helpers** - Create the contextvar setter and resetter, the pseudonym function and the trace id mapping (spec Section 5).
5. **Factories** - Implement `build_observer` and `wrap_llm` with the lazy import helper, returning the inputs unchanged when the flags are off and raising `ConfigError` with an install hint when a package is missing.

**Done when:** `test_adapters_factory.py`, `test_trace_context.py` and the new `tests/test_config.py` tests pass, and `ruff` and `mypy --strict` are clean.

## Phase 2: OpenTelemetry observer

**Goal:** every event becomes an OTel span through the `Observer` port, with correct trace mapping, error status and failure isolation.

**Covers:** RF-10 OTel adapter; AC-2, AC-3, AC-5 (OTel part).

**Steps:**

6. **OtelObserver** - Implement the observer that turns each event into a retroactive span with the `app.*` attributes, the pseudonymized ids and the sanitized `data` flattened, grouped under the run root (spec Sections 3 and 5).
7. **OTLP exporter wiring** - Build the OTLP/HTTP batch exporter from the settings, with a bounded flush and shutdown, and export errors reported once to stderr without content.
8. **Factory integration** - Make `build_observer` compose the OTel observer with the base observer when `OTEL_ENABLED=true`, and export the new names from the observability package.

**Done when:** `test_otel_observer.py` passes (span mapping, error status, root, failing exporter) and the privacy test for spans in `test_adapters_privacy.py` passes.

## Phase 3: Langfuse decorator, hand-off, docs and ADR

**Goal:** the LLM call can be recorded in Langfuse without changing its result, the whole chain is proven with a real worker run, and the documentation and ADR are in place.

**Covers:** RF-10 Langfuse adapter; AC-4, AC-5 (Langfuse part), AC-6, AC-9, AC-10; live check of AC-4.

**Steps:**

9. **GenerationSink and LangfuseSink** - Define the sink protocol and the SDK-backed implementation, isolating the SDK version and the bounded flush (spec Section 5).
10. **LangfuseLLMClient** - Implement the decorator that times the call, records one metadata-only generation (text only with `LOG_PAYLOADS=true`), re-raises inner errors unchanged and swallows sink failures.
11. **Factory integration** - Make `wrap_llm` return the decorator when `LANGFUSE_ENABLED=true`, correlating through the trace context.
12. **Privacy and hand-off tests** - Write the tests that prove no forbidden key reaches any backend and that a real `ContextWorker` run reaches the OTel observer under one trace id with the wrapped client in use (spec Section 7).
13. **Live check test** - Write the optional live test, skipped without `LIVE_APPROVED=1`, following the cap and assertions of spec Section 7.
14. **ADR-015 and docs** - Write the ADR and add the "Adapters" section to the observability doc, including what is sent, what never is, and the hand-off RF-09 must implement.

**Done when:** `test_langfuse_llm.py`, `test_adapters_privacy.py`, `test_adapters_handoff.py` and `test_quality.py` pass, the full `make test` still passes with the default install, and `test_langfuse_live.py::test_generation_through_the_wrapper_with_a_real_model` is ready for the owner's approved run.
