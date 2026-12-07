# ADR-010 — Test levels, including live, and fake × real

Status: Accepted · Date: 2026-12-07

## Context
The LLM is non-deterministic and costs money; the rest of the system is deterministic.

## Decision

| Level | What | Dependencies | Runs in |
|---|---|---|---|
| L1 Unit | Pure functions: readiness table, routing per state, calculator, investigation, guardrails | none | `make test` |
| L2 Contract | Pydantic and Go structs, MCP request/response/errors, Python↔Go parity | none or fixtures | `make test` |
| L3 Integration | Repositories, optimistic lock, authorization, RAG against pgvector | real PostgreSQL | `make test` |
| L4 End to end (recorded) | Full workflow with `FakeLLMClient` using recorded Analyzer outputs; real Go MCP and DB | real MCP + DB, fake LLM | `make test` |
| L5 Live | The 7 demo scenarios with the real LLM | real LLM key | `make live` (manual, not in CI) |
| Evals | Quality of the non-deterministic parts | fake or real LLM | `make evals` |

Rules:
- **Fake × real**: the LLM is always faked in L1–L4; everything else is real from L3 up. Never mock the database in L3+.
- Recorded outputs are stored as fixtures and refreshed deliberately.
- Browser E2E (Playwright) for UI criteria in RF-11.
- Results are reported as they are, including skipped tests.

## Alternatives
- Mock everything: green but untrustworthy. Real LLM everywhere: flaky, costly.

## Consequences
- `make test` needs only Docker Postgres, no key. `make live` needs the user's key.
