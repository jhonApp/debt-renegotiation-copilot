# ADR-008 — Simulated authentication and double authorization

Status: Accepted · Date: 2026-12-07

## Context
Real authentication is out of scope, but broken object level authorization (manager × customer × contract) is the main risk of the domain.

## Decision
- Authentication is simulated: header `X-Manager-Id`.
- A table links managers to customers.
- Authorization is checked in FastAPI **before any retrieval** (403 on failure) and again in Go for every tool (`manager_id ↔ customer_id ↔ contract_id`, error `NOT_AUTHORIZED`).
- The session is validated against the authorized customer when it is loaded.

## Alternatives
- Check only at the edge: any internal bug or future caller bypasses it.
- Real OIDC: out of scope for a local POC.

## Consequences
- Two implementations of the same rule; both covered by tests (see [security](../security.md)).
- The simulated header must never be presented as real authentication.
