# ADR-005 — Investigation questions by template

Status: Accepted · Date: 2026-12-07

## Context
When information is missing the manager needs a natural question to ask the customer.

## Decision
A static `TOPIC_CATALOG` in `investigation.py` maps each blocker code to title, description and a ready natural-language question. No LLM Question Phraser. Unknown blockers become `HUMAN_REVIEW`. Topics are deduplicated; only `ASK_CUSTOMER` blockers become topics and the others are passed on untouched.

## Alternatives
- LLM-phrased questions: variable tone and cost, another unverified output; deferred (DP-05).

## Consequences
- Deterministic, testable, zero extra LLM cost.
- Wording is limited to the catalog; coverage is observed through `investigation.result` (unknown blockers preserved).
