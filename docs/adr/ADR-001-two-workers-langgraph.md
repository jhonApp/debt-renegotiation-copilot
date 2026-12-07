# ADR-001 — Two workers, each one LangGraph node

Status: Accepted · Date: 2026-12-07

## Context
We need an agentic flow where understanding (needs an LLM) is separated from deciding (must be deterministic and auditable). The demo is 10 minutes, local.

## Decision
Exactly two logical workers, each a single LangGraph node: **Context Intelligence** (understands) and **Decision Worker** (decides, no LLM). Internal responsibilities are plain Python functions, not services, independent agents or async processes. No loop waiting for the manager; a new message starts a new run.

## Alternatives
- One node per step (9+6 nodes): more graph plumbing, no isolation benefit.
- Independent agents or microservices: operational cost with no POC value.
- No LangGraph (plain functions): simpler, but the case expects a workflow with conditional routing and checkpointable state.

## Consequences
- Small graph, easy to test: routing is a `match/case` function tested per state.
- Step-level observability must be emitted by our own code (events `node.*`), not by the graph.
- Splitting into services later is possible because steps are functions behind ports.
