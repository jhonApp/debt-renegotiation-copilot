# Evaluation and functional verification

Status: Draft · Date: 2026-12-07 · Links: [PRD RF-12](PRD.md) · [ADR-010](adr/ADR-010-test-levels.md) · [observability](observability.md)

## What is deterministic and what is not

| Part | Nature | Verified by |
|---|---|---|
| Readiness R1..R5, routing, calculator, investigation topics, response validation, authorization, optimistic lock | Deterministic | Unit/contract/integration tests (L1–L4), exact expectations |
| Analyzer (intent, facts, hypotheses, conflicts) | LLM | Evals |
| RAG retrieval | Probabilistic ranking | Evals (Recall@K, Precision@K) |

Evals cover only the non-deterministic parts. Tests never call the real LLM; `make live` and `make evals` may.

## Dataset (`evals/dataset`)

20–30 labelled fictional conversations with intent, declared facts, conflicts and relevant documents. Must include hard cases: contradictory income, vague capacity, ambiguous objective, message with no new information, invented financial value, malicious document.

A **held-out test subset** is never used to tune prompts. Tuning uses the rest. New cases from real problems follow [observability](observability.md).

## Graders (code first)

1. Evidence reference exists in the context?
2. Extracted value matches the text?
3. Facts and hypotheses kept separate?
4. Conflict detected when the case has one?
5. Retrieved doc ids vs labelled relevant ids.

An LLM judge is used only for something semantic that code cannot check, and must be allowed to answer "Unknown" (counted separately, never as pass).

## Metrics

Intent Accuracy · Fact Extraction Accuracy · Evidence Groundedness · Unsupported Inference Rate · Conflict Detection · Recall@K and Precision@K (RAG).

### Tool and flow metrics

Computed from the events in [observability](observability.md) and the seven demo scenarios, not from the labelled dataset alone.

| Metric | Question | Source |
|---|---|---|
| Tool Selection Accuracy | Did the agent call the right tool at the right step? | `mcp.call` events vs the expected calls of each demo scenario |
| Argument Accuracy | Were the arguments valid? | Rate of `INVALID_ARGS` from the Go server |
| Tool Success Rate | How many calls succeeded? | `mcp.call` by tool and error code |
| Retry Rate | How often was a retry needed? | `mcp.call` and `llm.call` retries |
| Latency p50 / p95 | How long does each step take? | `node.*` events, `/debug/metrics` |
| Cost per run | How many tokens per run? | `llm.call` input/output tokens |
| Resolution Rate | In how many of the seven scenarios does the flow end in the expected route and status with no manual step? | Demo scenarios (L4 and L5) |

Customer satisfaction is out of scope: the POC uses fictional data and has no real customer. No targets until a baseline is measured (see below).

## Repeats and pass^k

Each case runs several times (default 3) to capture non-determinism. Report per-case pass rate and pass^k (case counts only if all k attempts pass) next to the mean.

## Baseline before targets

First run measures a baseline and is stored in `evals/reports/`. No targets and no invented numbers: targets are set only after a measured baseline, by the owner. Reports state model, prompt version, dataset version and k.

## Functional verification

The seven demo scenarios ([PRD](PRD.md) §7) run end to end with recorded Analyzer outputs in CI (L4) and with the real LLM via `make live` (L5). The same `/debug` data is used to assert steps, routes and statuses.

## Commands

`make test` (L1–L4) · `make live` (L5) · `make evals` (dataset, report in `evals/reports/`).
