# HLD — High-level design

Status: Draft · Date: 2026-12-07 · Links: [PRD](PRD.md) · ADR-001..011 · [security](security.md) · [observability](observability.md)

Living document: describes the system as designed today. Nothing is implemented yet.

## 1. Style

Minimal Hybrid Deterministic Agentic Workflow with Context-Aware RAG ([ADR-001](adr/ADR-001-two-workers-langgraph.md)). Principles: KISS, YAGNI, separation of concerns, deterministic first, secure by design, responsible AI, human in the loop.

## 2. C4 — Context

```mermaid
C4Context
  Person(manager, "Bank manager", "Conducts the renegotiation conversation")
  System(poc, "Decision Intelligence POC", "Understands context, investigates gaps, simulates alternatives")
  System_Ext(llm, "LLM Provider", "OpenRouter by default (ADR-012)")
  Rel(manager, poc, "Messages, reviews, decides", "HTTPS")
  Rel(poc, llm, "Conversation analysis only", "HTTPS")
```

## 3. C4 — Container

```mermaid
C4Container
  Person(manager, "Bank manager")
  Container(web, "Manager Workspace", "React + TypeScript (Vite)", "Single screen with panels")
  Container(api, "Python Application", "FastAPI + LangGraph", "Two workers, adapters")
  Container(mcp, "Go MCP Server", "Go, MCP over HTTP", "3 tools, domain rules, calculator")
  ContainerDb(db, "PostgreSQL + pgvector", "", "Domain data, sessions (JSONB), knowledge_chunks")
  System_Ext(llm, "LLM Provider", "")
  Rel(manager, web, "Uses")
  Rel(web, api, "POST /messages, GET /debug/*", "JSON, X-Manager-Id")
  Rel(api, mcp, "Single MCP client", "MCP/HTTP")
  Rel(api, db, "SessionRepository, RAG", "SQL")
  Rel(mcp, db, "Domain repositories", "SQL")
  Rel(api, llm, "LLMClient", "HTTPS")
```

Nothing but the Python app runs inside LangGraph. The web, MCP server, LLM and database are reached through adapters.

## 4. C4 — Component (Python application)

```mermaid
C4Component
  Container_Boundary(api, "Python Application") {
    Component(http, "FastAPI routes", "Auth (X-Manager-Id), validation, trace_id")
    Component(graph, "LangGraph", "Two nodes: context_intelligence -> decision")
    Component(cin, "Context Intelligence Worker", "Steps 1-9 as plain functions")
    Component(dec, "Decision Worker", "Readiness, routing, investigation.py, simulation, response, persist")
    Component(ports, "Ports", "SessionRepository, McpClient, EmbeddingProvider, LLMClient, Observer")
    Component(adp, "Adapters", "Postgres, MCP HTTP, sentence-transformers, OpenRouter, JSONL/in-memory observer")
  }
  Rel(http, graph, "invoke")
  Rel(graph, cin, "node 1")
  Rel(graph, dec, "node 2")
  Rel(cin, ports, "uses")
  Rel(dec, ports, "uses")
  Rel(ports, adp, "implemented by")
```

Context Intelligence steps: 1 Session Retrieval → 2 Structured Retrieval (MCP `get_customer_context`) → 3 Semantic Retrieval (pgvector, top-3) → 4 Context Builder → 5 Context Validator → 6 Input Guardrails → 7 LLM Conversation Analyzer → 8 Output Guardrails → 9 Consolidate and Persist (optimistic lock).

Decision Worker steps: A Readiness (`validate_decision_readiness`) → conditional routing (`match/case`) → B Investigation Topics (NOT_READY) or C Simulation (READY) → D Response Builder → E Response Validation → F Persist Decision State → END.

| Readiness | Route |
|---|---|
| READY | Decision Simulation |
| NOT_READY | Investigation Topics; `REFRESH_SYSTEM` and `HUMAN_REVIEW` blockers preserved |
| ERROR | Controlled failure, no simulation |
| UNSUPPORTED | Human referral |

## 5. C4 — Component (Go MCP server)

```mermaid
C4Component
  Container_Boundary(mcp, "Go MCP Server") {
    Component(h, "MCP Tool Handlers", "get_customer_context, validate_decision_readiness, simulate_renegotiation")
    Component(authz, "Authorization", "manager_id <-> customer_id <-> contract_id")
    Component(svc, "Domain Services", "Context, Readiness (R1..R5), Simulation")
    Component(calc, "Financial Calculator", "int64 cents")
    Component(repo, "Repositories", "customers, contracts, debts, conditions, links")
  }
  Rel(h, authz, "checks")
  Rel(h, svc, "calls")
  Rel(svc, calc, "uses")
  Rel(svc, repo, "reads")
```

Read-only on financial data. Every tool takes `trace_id`, `session_id`, `manager_id`.

## 6. Boundaries

| Boundary | Access | Note |
|---|---|---|
| Manager Workspace | HTTP to FastAPI | Never talks to Go or the DB |
| Python app | — | Owns workflow, session, RAG, LLM |
| Go MCP server | One MCP client in Python | Only 3 tools, allowlisted |
| LLM provider | `LLMClient` | Never calls tools; only the Analyzer uses it |
| PostgreSQL + pgvector | Adapters in Python and Go | Separate access paths, one database |

## 7. Data flow (one message)

1. FastAPI authenticates (`X-Manager-Id`), authorizes manager↔customer (403 before anything else), creates/reads `trace_id`.
2. Context Intelligence loads the session, calls MCP, searches RAG, builds and validates context, applies input guardrails, calls the Analyzer, validates output (1 retry), persists new context with optimistic lock.
3. Decision Worker asks readiness, routes, builds topics or simulation, validates the response, persists the decision.
4. FastAPI returns `DecisionResponse`. A new message starts a new run that reloads state. There is no waiting loop.

## 8. Data and trust

- RAG is never the source of balance, rate, eligibility or financial rule; only MCP is.
- LLM outputs are untrusted; financial values from the LLM are never official.
- Retrieved documents and messages are delimited data, never instructions.
- Money is int64 cents ([ADR-007](adr/ADR-007-money-int64-cents.md)).

## 9. Persistence

| Store | Content |
|---|---|
| Domain tables (Go) | customers, contracts, debts, renegotiation_conditions, manager_customer_links |
| `sessions` (Python) | `session_id`, `customer_id`, `context_version`, state JSONB, decision JSONB |
| `knowledge_chunks` | `id, doc_id, doc_type, customer_id, content, embedding` |

## 10. Contracts

`MessageRequest`, `DecisionResponse`, `ValidatedContextState`, `AnalysisOutput` (Pydantic) and the MCP tool request/response/error structs (Go), versioned and covered by contract tests. Errors: `NOT_AUTHORIZED`, `NOT_FOUND`, `INVALID_ARGS`, `STALE_CONTEXT`. Consistency: `simulation != null` only if `readiness.status == READY`; response `context_version` equals the state's.

## 11. Deployment (local)

`docker-compose.yml`: `postgres` (pgvector), `mcp-server`, `api`, `web`. Makefile: `up down seed ingest test check live evals`. Secrets by environment variables only.
