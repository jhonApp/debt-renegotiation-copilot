# ADR-009 — Layers and dependency rule

Status: Accepted · Date: 2026-12-07

## Context
Mixed concerns make deterministic steps hard to test and swap.

## Decision
Dependencies point inward only.

**Python**: `contracts` (Pydantic, no deps) ← `domain functions` (pure steps: validator, builder, guardrails logic, investigation, routing) ← `workers/nodes` (compose steps) ← `api`. `ports` (protocols) are defined next to the functions that use them; `adapters` (Postgres, MCP HTTP, Anthropic, sentence-transformers, observers) implement ports and are wired only in a composition root. Pure functions never import adapters.

**Go**: `handler` → `service` → `repository` → PostgreSQL. `domain` types and the `calculator` are pure and import nothing from handler or repository. Authorization is a service-level concern invoked by every handler.

**TypeScript**: `api client` → `state/hooks` → `components`; components do not call `fetch` directly.

Enforced in review and by a simple import-check in `make check`.

## Alternatives
- Free structure: faster at first, harder to test with fakes.

## Consequences
- Fakes are trivial (ports), so tests never need the real LLM or network.
- Some boilerplate for ports; acceptable.
