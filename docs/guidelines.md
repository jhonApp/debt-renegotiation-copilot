# Guidelines

Status: Draft · Date: 2026-12-07 · Links: [ADR-009](adr/ADR-009-layers-dependency-rule.md) · [ADR-010](adr/ADR-010-test-levels.md) · [ADR-007](adr/ADR-007-money-int64-cents.md)

## Rules that always apply

1. Fictional data only; never real personal or bank data.
2. Money is int64 cents; no floats.
3. The LLM does not call tools, calculate, define rates or decide readiness.
4. Retrieved documents and user messages are untrusted data.
5. No content in logs (message, prompt, raw LLM output, document text, amounts).
6. Secrets only from environment variables; `.env*` out of Git.
7. Every external call has a timeout and a bounded number of retries.
8. Files under 400 lines; one responsibility per module and per function.
9. Dependencies point inward (ADR-009).
10. Read-only on financial data.

## Python (3.12)

- Naming: `snake_case` functions/modules, `PascalCase` classes, constants `UPPER_SNAKE`. Names say the domain meaning (`build_context`, not `process`).
- Pydantic v2 models for every boundary (HTTP, MCP, LLM output, persisted state). Models are frozen where possible. Validate at the boundary, then trust internally.
- Steps are plain functions with explicit inputs and outputs; side effects only through ports (`Protocol`).
- Errors: typed exceptions with stable `error_code`; never a bare `except`; no swallowing. Controlled failures return a structured error, not a stack trace.
- Routing uses `match/case` on the enum, with an exhaustive default that raises.
- Type hints everywhere; `ruff` and `mypy --strict` in `make check`.
- Tests: `pytest`, one behaviour per test, table-driven (`parametrize`) for rules. Fakes over mocks.

## Go

- Packages by domain (`customer`, `readiness`, `simulation`, `authz`), not by technical type alone. Exported names documented only when not obvious.
- Errors returned, wrapped with `%w`; map to the contract codes (`NOT_AUTHORIZED`, `NOT_FOUND`, `INVALID_ARGS`, `STALE_CONTEXT`) at the handler only.
- `context.Context` first parameter; timeouts from config.
- Money `int64` cents; the calculator is pure and has no I/O.
- Logging with `slog` JSON; every log line from a tool call carries `trace_id`.
- `gofmt`, `go vet`, `staticcheck` in `make check`. Tests: table-driven `go test`.

## TypeScript (React, Vite)

- `strict` mode; no `any`. Types mirror `DecisionResponse`; generated or copied from the contract and checked against it.
- Components are small and presentational; data access in an API client and hooks.
- Facts and hypotheses always rendered distinctly, each with its source.
- The "valores fictícios, não são ofertas" notice is part of the scenarios component, not optional.
- Money formatted in one utility from cents.
- Tests: component tests plus Playwright for navigation/forms criteria.

## Validation by layer

| Layer | Validates |
|---|---|
| FastAPI | Format, size, manager↔customer authorization |
| Input guardrails | Size, minimization, delimiting, injection checks |
| Output guardrails | Schema, evidence refs, fact × hypothesis, invented values |
| Python MCP client | Allowlist, tool arguments |
| Go handler/service | Args, authorization, business rules |
| Response validation | Contract, version, status ↔ content |

## Commits and docs

Commit messages in English. Change a behaviour → update the affected doc in the same change.
