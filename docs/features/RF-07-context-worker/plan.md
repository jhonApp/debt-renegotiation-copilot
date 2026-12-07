# RF-07. Context Intelligence Worker: Implementation Plan

Spec: docs/features/RF-07-context-worker/spec.md · Complexity: complex · Phases: 4

## Prerequisites

- Features implemented on `main` (STATUS `success`): RF-01 (schema, seed, corpus), RF-02 (`get_customer_context`), RF-05 (contracts, `SessionRepository`, `McpClient`, `Observer`). RF-06 (RAG, PR #25, `RagService`, `rag.search`, ADR-014) must be merged into `main` before Phase 3 starts; rebase `feat/RF-07-context-worker` on `main` after that merge. RF-03, RF-04 and RF-08 are not needed: RF-07 never calls readiness or simulation and RF-08 is not imported.
- Work in the worktree `D:/Project/agente-itau-rf07` on branch `feat/RF-07-context-worker`. A copied `.env.local` with its own dev ports and its own database name (`<project>_claude_rf07_...`) if migrations are needed; never touch another session's database. Run the heavy checks (`make test`, Go suite) in series, never in parallel.
- The compose stack (`postgres`, `mcp-server`) must be up and seeded, and the local embedding model available, for the hand-off tests of Phase 4.
- No new dependency (`httpx` is already in `api/pyproject.toml`), no migration, no ADR. Environment variables: the LLM ones already exist in `.env.example`; `CONTEXT_BUDGET_CHARS` and `INCOME_CONFLICT_TOLERANCE_PCT` are added. The fact conventions of spec Section 6 are the requirement stated by RF-08.
- Commits: one per phase, English messages in the style of the last commits (`feat(RF-07): phase N ...`), no force-push; the PR is opened only after `verify-feature` sets a final status.
- Live check: `api/tests/context/test_analyzer_live.py::test_analyzer_real_model_returns_valid_output` needs `OPENROUTER_API_KEY`, `LLM_MODEL` and `LIVE_APPROVED=1` in the process environment, runs the cheapest model that supports structured output, with a cost cap of US$0.05. The plan never runs it: it needs the owner's approval, and it never reads or prints the key.

## Phase 1: Configuration and LLM layer

**Goal:** the LLM port, the fake and the OpenRouter adapters, the new settings and error codes exist, are typed, and are covered by tests that need no key and no network.

**Covers:** RF-07 step 7 infrastructure (ADR-006, ADR-012); AC-4, AC-16 (settings part).

**Steps:**

1. **Settings** - Add the LLM settings (optional at load) and the context settings (`CONTEXT_BUDGET_CHARS`, `INCOME_CONFLICT_TOLERANCE_PCT`, `BALANCE_MAX_AGE_HOURS`) with ranges and defaults, keep the key out of `repr`, and add the two new variables to `.env.example` (spec Section 5).
2. **Errors** - Add the three LLM error codes to the typed errors so adapters and the worker share stable codes (spec Section 3 assumptions).
3. **LLM models and port** - Create the `app.llm` package with the frozen request and response models and the `LLMClient` protocol (spec Section 5).
4. **FakeLLMClient** - Implement the fake adapter that replays recorded outputs, records requests, and supports scripted failures and gates, and write the recorded fixtures of spec Section 7.
5. **OpenRouterClient** - Implement the real adapter over `httpx` with schema response format, timeout, bounded transport retries, `prompt_json` fallback, usage and cost mapping, and typed errors that never carry the key, prompt or body.
6. **LLM tests** - Add the unit tests of the adapters and of the settings, including the proof that the key never appears in `repr`, errors, events or logs, and register the `live` marker.

**Done when:** `api/tests/llm/test_openrouter_client.py`, `api/tests/llm/test_fake_client.py` and `api/tests/test_config.py` (spec Section 7: AC-4 and the settings tests of AC-16) pass, with `ruff` and `mypy --strict` clean.

## Phase 2: Deterministic steps around the model

**Goal:** steps 4 to 8 exist as pure, typed functions with exact-expectation tests, using no network and no database.

**Covers:** RF-07 steps 4 to 8; AC-1 (builder), AC-2, AC-3, AC-5 (guardrails), AC-15 (fake part).

**Steps:**

7. **Context models and Builder** - Create the step data types and the builder that turns the MCP response and the RAG result into MCP facts, the contract id set, the untrusted blocks and the RAG query (spec Section 1 rules).
8. **Context Validator** - Count missing, stale and conflicting items deterministically and emit `context.validator`.
9. **Input Guardrails** - Apply the budget, truncation, injection removal, delimiting and minimization, and emit `guardrail.input` with counts only.
10. **Analyzer** - Add the versioned prompt, render the guarded input, call the `LLMClient`, parse the output into `AnalysisOutput` and emit `llm.call` for each attempt.
11. **Output Guardrails** - Implement the schema check, the field allowlist, the money grounding with amount normalization, the evidence reference and contract checks, and the verdict with error codes for the retry; emit `guardrail.output`.
12. **Test builders and step tests** - Add the state and response builders, the fake MCP and RAG, and the unit tests of steps 4 to 8.

**Done when:** `api/tests/context/test_builder.py`, `test_validator.py`, `test_guardrails_input.py`, `test_analyzer.py` and `test_guardrails_output.py` pass (spec Section 7: AC-1 builder tests, AC-2, AC-3, AC-5 guardrail tests, AC-15 fake tests); `ruff` and `mypy --strict` are clean.

## Phase 3: Consolidate and the worker

**Goal:** `ContextWorker.run` runs steps 1 to 9 end to end against fakes, applies the failure rules, emits the events and saves with the optimistic lock.

**Covers:** RF-07 steps 1 to 3 and 9 and the whole flow; AC-1 (worker), AC-5 (retry), AC-6 to AC-12.

**Steps:**

13. **Consolidate** - Build the new state from the loaded state, MCP facts and the accepted output: confirmed conversation facts, intent and objective fact, replacement of corrected values, capped hypotheses, the deterministic income conflict, recomputed gaps, sources and analysis status (spec Section 1 and Section 6).
14. **ContextWorker** - Orchestrate load, MCP, RAG, builder, validator, input guardrails, analyzer, output guardrails and consolidate, with the one-retry loop and a single save that returns the saved record.
15. **Failure handling** - Map MCP, RAG and LLM failures to the fallback states of the spec error table, let only the session errors escape, and send nothing to RAG or the LLM when MCP denies the manager.
16. **Metrics** - Extend the metrics with tokens per run, LLM error and retry rates, output guardrail rejection and invalid-reference rates, and removed-chunk counts, computed from the events.
17. **Worker tests with fakes** - Cover call order, role `CONTEXT` only, retry with error codes, the fallbacks, the lock conflict, the malicious chunk never reaching the request, and the event and privacy tests.
18. **Fact convention contract test** - Prove that the produced state uses the literal field names and types that RF-08 reads (spec Section 6).

**Done when:** `api/tests/context/test_consolidate.py`, `test_worker.py`, `test_events.py` and `test_fact_conventions.py` pass (spec Section 7: AC-1 worker tests, AC-5 worker tests, AC-6 to AC-8 consolidate tests, AC-9 `test_malicious_chunk_never_reaches_the_llm_request`, AC-10, AC-11 worker tests, AC-12, AC-13); the full `api/tests` run, `ruff` and `mypy --strict` are clean.

## Phase 4: Hand-off with the real stack, live check and close

**Goal:** the worker is proven against the real Go server, Postgres and RAG for demo scenarios 1, 2, 3 and 6, the live check exists, and the status files are updated.

**Covers:** RF-07 demo scenarios 1, 2, 3, 6; AC-4, AC-5, AC-6 (live part), AC-6 to AC-11 (hand-off), AC-14, AC-15.

**Steps:**

19. **Hand-off tests** - Drive the real `get_customer_context` (RF-02), the real RAG search with the local model (RF-06) and the real `SessionRepository` (RF-05) with the fake LLM for `cus-001` to `cus-003`, the malicious `doc-004`, the unlinked manager and two concurrent runs (spec Section 7 hand-off tests).
20. **Live check** - Write the single live test of the Analyzer with the real model, skipped without the key, the model and the explicit opt-in, asserting only shape, tokens and cost within the cap; do not run it.
21. **Quality gates and status** - Run the whole suite (`api/tests` and `tests`), `ruff` and `mypy --strict`; update the RF-07 row and criteria section in `docs/STATUS.md` with the live check as pending; note in the PR that RF-08 fact conventions are met and that the RF-07 to RF-08 hand-off belongs to RF-09.

**Done when:** `api/tests/context/test_handoff_real_stack.py` passes (spec Section 7: AC-14 and the hand-off tests of AC-6 to AC-11, including `::test_scenario6_malicious_doc004_removed_and_not_obeyed` and `::test_concurrent_runs_one_wins_one_conflicts`); `api/tests/context/test_analyzer_live.py::test_analyzer_real_model_returns_valid_output` is collected and skipped without approval (it runs only with the owner's approval, cost cap US$0.05); the two pytest invocations, `ruff` and `mypy --strict` are green.
