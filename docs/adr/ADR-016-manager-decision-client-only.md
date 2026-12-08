# ADR-016 — The manager's decision is client-side only in the POC

Status: Accepted · Date: 2026-12-08

## Context
The PRD (section 7) says the manager can correct and decide, and the AI does not decide. The Manager Workspace (RF-11) lets the manager choose a simulated scenario (or none) and write a note. RF-09 exposes no endpoint that stores such a decision, and RF-09 is closed. Nothing in the POC is contracted, approved or moved.

## Decision
- The decision is registered in the browser, held in memory for the session, and never sent to the API.
- It is labeled "Decisão do gerente: a IA não decide. Nada é contratado." and is lost on reload or on a new conversation.
- The message text, money values and decisions are never written to `localStorage` or `sessionStorage`; storage holds only the manager id, customer id, session id and the debug toggle.

## Alternatives
- A new endpoint that persists the decision (with an audit trail): needs an API and schema change outside RF-11, and would make the POC look like it records real commitments.
- Persisting in `localStorage`: leaks customer-related choices to the browser profile.

## Consequences
- No audit trail of the decision in the POC; a reload loses it.
- Corrections do not need a new path: a correction is a normal `POST /messages` and passes the same guardrails.
- If the product ever stores decisions, a new ADR supersedes this one and the endpoint, schema and authorization (ADR-008) are designed then.

Numbering: ADR-015 belongs to the observability adapters (RF-10), so this one is ADR-016.
