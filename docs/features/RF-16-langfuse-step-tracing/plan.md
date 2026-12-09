# RF-16. Langfuse step-level tracing (optional): Implementation Plan

Spec: docs/features/RF-16-langfuse-step-tracing/spec.md · Complexity: medium · Phases: 4

## Prerequisites

- RF-09 (the agent turn) and RF-10 (Langfuse adapter, trace context, factories) are `success` in `docs/STATUS.md`. RF-14 is `success` and must stay untouched. RF-15 runs in parallel in another worktree and shares no files.
- Work on branch `feat/RF-16-langfuse-step-tracing` in its own worktree, with its own port and database name only if integration tests need them (the tests of this feature use fakes and need no database).
- No new dependency: `langfuse>=5,<6` is already in the extra and the dev group, so the `dependencies` gate must not fire. Run `uv sync --extra observability` (or the dev group) so the SDK signature test can import it.
- Follow the project's conventions: files under 400 lines (ADR-009), commit after each phase, tests added without weakening any existing assertion.
- The live check needs the owner's Langfuse US keys in the process environment and `LIVE_APPROVED=1`. The plan never runs it and never reads or prints a key.
- Expected gates (computed by `gate-approver` from the diff, never by the implementer): `security` (owner only), `adr` (ADR-019); `dependencies`, `schema` and `architecture-contract` must not fire.

## Phase 1: Pure building blocks and SDK check

Goal: the tree, the summaries and the redaction exist as pure, tested code, and the installed SDK is proven to support the calls the sink needs.
Covers: RF-16 (PRD row), AC-3, AC-4, AC-7 (builder part), AC-9 (builder part).

1. **SDK signature test** - Inspect the installed Langfuse 5.3.0 offline for explicit start and end times, trace-level session, user and tags, and scores with a data type. Record which timing path (direct, OTel fallback, or duration in metadata) the sink will use, as described in Section 3 of the spec.
2. **Turn records and tree builder** - Add the pure records and the builder that turns a bag of events, generations, notes and the final response into the observation tree, using interval containment with the 2 ms tolerance, retry folding, rule and scenario children and the generation under the Analyzer.
3. **Summaries and redaction** - Add the per-step input and output objects for both payload modes, the forbidden-key re-check, the pseudonymization of ids and the root input and result summaries.
4. **Scores in the builder** - Derive `readiness_status`, `tool_success` and `analysis_accepted` from the events and the final response, including the failed-turn cases.

Done when: `test_turn_trace.py` (tree shape, parents, tolerance, retries, generation, rules, scenarios, failed turns, scores, SDK signature test) passes, with the full existing api suite still green.

## Phase 2: Capture and wiring

Goal: with the flag on, a real turn fills the bag and reaches a sink as one trace; with the flag off nothing changes.
Covers: RF-16, AC-1, AC-2, AC-4, AC-10 (concurrency).

5. **Turn bag** - Add the per-turn collector in a contextvar with the no-op `note_step`, following the trace-context pattern.
6. **Workflow runner** - Create and reset the bag around a turn when tracing is enabled, note the manager message and the final response, and leave behaviour untouched when it is not.
7. **MCP client and RAG service hooks** - Add the one-line `note_step` call to the MCP call path and to the retrieval search, so step inputs and outputs are available when payloads are on.
8. **Langfuse trace adapter** - Add the observer that appends events to the bag and builds and sends the trace at the end of the run, the recorder sink for the model generation, and the SDK-isolated trace sink.
9. **Factories and composition** - Extend the observer factory and the LLM wrapper factory for the flag, pass the tracing switch to the runner in the composition root, and keep both factories returning their input when the flag is off.

Done when: `test_langfuse_trace_observer.py` (flag-off identity, ids, session, tags, recorder sink without SDK call, concurrency), `test_adapters_factory.py` additions and `test_run_events.py` additions pass, and the existing suites (`test_langfuse_llm.py`, `test_otel_observer.py`, `tests/http`, `tests/workflow`) are green unedited.

## Phase 3: Privacy, isolation and hand-off

Goal: both payload modes are proven safe, adapter failures never touch a response, and a real turn reaches the sink end to end.
Covers: RF-16, AC-5, AC-6, AC-7, AC-8, AC-11.

10. **Failure isolation and flush** - Swallow builder and sink errors with the one-line stderr class report, and add the background flush that is never joined on the response path and runs one thread at a time, plus the shutdown flush of the trace sink.
11. **Privacy proofs** - Add tests for payloads off and on over every field of a full turn, covering forbidden keys, pseudonyms, amounts, chunk text and sentinel secrets.
12. **Hand-off test** - Drive a turn through the real runner, graph and both workers with fake MCP, RAG, sessions and LLM into a fake sink, for a READY and a NOT_READY turn.

Done when: `test_langfuse_trace_privacy.py`, `test_langfuse_trace_handoff.py` and the failure and flush tests of `test_langfuse_trace_observer.py` pass, and the whole api suite, ruff and mypy are green.

## Phase 4: Documentation and live check

Goal: the decision and the behaviour are documented and the live check is ready for the owner to run.
Covers: RF-16, AC-12.

13. **ADR-019** - Write the decision extending ADR-015 and ADR-011 (events to a per-turn tree, payload policy, scores, flush, 403 without trace), with the SDK evidence from step 1; leave ADR-015 unedited.
14. **Observability documentation** - Add the section on step-level tracing to the observability doc (tree, payload table, scores, `LOG_PAYLOADS` for text, session grouping, limits) and correct the line that says Langfuse wraps only the LLM call.
15. **Live check** - Add the owner-approved live test with its recorded fixture, the REST API fetch and the run instructions (copy into the api container, use the container environment, print no key); mark the criterion `live pending` in the status file.

Done when: `test_langfuse_trace_live.py::test_live_trace_tree_in_langfuse` is skipped by default in the full suite and is run by the owner with approval (status `pending` until then); the docs, ADR-019 and the status row are consistent with the spec.
