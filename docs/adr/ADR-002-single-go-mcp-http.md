# ADR-002 — Single Go MCP server over HTTP

Status: Accepted · Date: 2026-12-07

## Context
The case requires a Go MCP server exposing domain data and capabilities, used by a Python agent. Both workers need domain access.

## Decision
One Go MCP server (official Go MCP SDK, HTTP transport) with three tools: `get_customer_context`, `validate_decision_readiness`, `simulate_renegotiation`. One MCP client in Python shared by both workers, with a tool allowlist. Structure: handler → domain service → repository → PostgreSQL. Read and simulate only.

## Alternatives
- stdio transport: awkward with Docker Compose and separate containers.
- One server per worker: duplicates authorization and data access.
- `search_knowledge` as a fourth tool: rejected, RAG lives in Python ([ADR-004](ADR-004-simplified-rag-python.md)).

## Consequences
- Domain rules and money calculations exist in exactly one place (Go).
- Authorization is re-checked in Go ([ADR-008](ADR-008-simulated-auth-double-authorization.md)).
- Every call carries `trace_id`, `session_id`, `manager_id`; Go logs the same `trace_id`.
- Go and Python contracts must be kept in sync through contract tests.
