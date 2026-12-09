# RF-16 live check (AC-12): trace tree delivered to Langfuse

- **Date:** 2026-12-09
- **Commit under test:** 128b308 (branch `feat/RF-16-langfuse-step-tracing`; the application code is that of ec30b66, later commits only add documents)
- **Model:** none (a recorded turn is replayed through the real `LangfuseTraceSink`; no model call)
- **Cost:** US$ 0
- **Backend:** Langfuse US cloud, keys read from the process environment of the api container, never printed or stored
- **Command:** `LIVE_APPROVED=1 python -m tests.observability.live_trace_check`, run from `/tmp/rf16` in the api container (copies of `api/app` and `api/tests/observability`; `/app` untouched)
- **Payloads:** off (`include_payloads=False`)
- **Result:** exit 0. Every assertion of `run_live_check` passed (root delivered, every expected observation present with the expected parent, generation and tool types, one `session_id`, pseudonymized `user_id`, no forbidden key in any input or output, no prompt text with payloads off, three scores delivered).

Trace id (run 2): `1e49b3e816dae530046b6ab778e25485`, session `25661003-1455-4fc9-abbb-5d4c0d255974`.
Scores: `analysis_accepted`, `readiness_status`, `tool_success`.

Observation tree read back from Langfuse (child <- parent):

```
manager_turn
  node.context_intelligence <- manager_turn
    session.load, mcp.call get_customer_context, rag.search, context.validator,
    guardrail.input, analyzer, guardrail.output, session.save   <- node.context_intelligence
      llm.complete <- analyzer
  node.decision <- manager_turn
    readiness, routing, investigation, simulation, response.validation, persist.decision   <- node.decision
      mcp.call validate_decision_readiness, rule.R1, rule.R2 <- readiness
      mcp.call simulate_renegotiation, scenario.cond-A, scenario.cond-B <- simulation
```

The check ran twice (a first run passed and printed a truncated line; the second run captured the full output above), so two traces exist in the project.
