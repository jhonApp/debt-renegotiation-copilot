# RF-11. Manager Workspace: Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split in the PRD) · Complexity: medium · Status: Draft · Date: 2026-12-08

## 1. Technical Overview

**What.** The single-screen React application of the HLD container "Manager Workspace" (`web/`, React 18 + TypeScript + Vite, replacing the RF-01 placeholder). The manager picks a simulated identity and a fictional customer, writes the conversation messages, and the screen shows the `DecisionResponse` of RF-09 in panels: conversation, context and evidence (facts, hypotheses and conflicts, visually distinct), readiness and investigation topics, simulation scenarios (always with the disclaimer "Valores fictícios, não são ofertas"), human review and the manager's decision, and an optional debug timeline over `GET /debug/*`. It talks to the API directly from the browser (`POST /messages`, `GET /debug/runs/{trace_id}`, `GET /debug/runs?session_id=`, `GET /debug/metrics`, `GET /healthz`), with `X-Manager-Id` and `X-Trace-Id`. No API change.

**Why.** PRD section 7 requires the demo to be usable by a manager: the disclaimer visible, facts and hypotheses distinct everywhere, "the manager can correct and decide (the AI does not decide)", the seven scenarios visible end to end, and a demo that fits 10 minutes (PRD sections 4, 7; HLD; docs/security.md T11 "Playwright check for the disclaimer"). The UI is the only place where a person can verify that "understand before recommending" holds, so it must never present a simulation as an offer, never hide a blocker and never show data for a manager without a link (ADR-008).

**Scope.**

**Included:**
- Core feature: one screen, panels, typed API client, state, pt-BR copy, loading, empty and error states, accessibility basics.
- Cross-cutting: the disclaimer (T11, RF-04 simulation output); simulated authentication shown as simulated (ADR-008, RF-09); the observability events as a read-only timeline (ADR-011, RF-05, RF-09); `X-Trace-Id` correlation (RF-09).
- Input contracts (Consumes, from RF-09): `DecisionResponse` of `POST /messages` (`session_id`, `context_version`, `readiness{status, rules[], blockers[], errors[]}`, `investigation_topics[]`, `pending_blockers[]`, `simulation{status, scenarios[]}|null`, `evidence{facts[], hypotheses[], conflicts[]}`, `errors[]`), the error body `{error_code, message, trace_id}`, the response header `X-Trace-Id`, the debug run contract `{trace_id, events[]}`, the runs list `{session_id, runs[]}`, `/healthz` `{status, llm_configured, knowledge}`.
- Output contracts (Provides): none consumed by another feature. The UI produces requests only: `MessageRequest` `{schema_version:"1", session_id, customer_id, message}` plus the headers above.
- Build and serving: `VITE_API_BASE_URL` build argument in `web/Dockerfile` and `docker-compose.yml`; `npm test` in the CI `web` job; UTF-8 repair of `web/index.html` and `web/src/main.tsx` (both contain mojibake from the RF-01 placeholder).
- A test-only fake-LLM API entry point and a bring-up script, so the browser checks are deterministic.

**Deferred:** persisting the manager's decision (needs a new API endpoint, outside this feature); conversation history reload from the server (no endpoint); a real customer list endpoint; i18n beyond pt-BR; mobile layout.

**Excluded:** any change to `api/app/**` (RF-10 owns `api/app/observability`, `config.py`, `pyproject` and `.env.example`; RF-11 touches none of them), real authentication, contracting or approval, charts and dashboards (PRD section 6).

**Requirements / Business Rules (from PRD sections 4 and 7, RF-09 contracts).**
- The disclaimer text is exactly "Valores fictícios, não são ofertas" and is visible on first load, in every state, and again inside the scenarios panel.
- Message: 1 to 4000 characters (the API limit, `MessageRequest`), counter shown; the body is far below the 64 KiB API limit.
- `X-Manager-Id` matches `^[A-Za-z0-9_-]{1,64}$` (`api/app/http/auth.py`); the UI validates the same regex before sending.
- Money is integer cents (ADR-007): kept as `number` (values never exceed 2^53-1 by contract), formatted as BRL with `Intl.NumberFormat("pt-BR", {style:"currency", currency:"BRL"})`, never divided into floats for arithmetic; the UI does no financial calculation.
- Facts, hypotheses and conflicts are three distinct kinds: a fact has a source and a confirmed flag; a hypothesis is never shown as a fact; a conflict with `blocking=true` is tagged "bloqueante".
- The simulation panel shows numbers only when `simulation.status` is `SUCCESS`. `NO_SCENARIOS`, `STALE_CONTEXT`, `ERROR` and a null simulation show a message and no numbers. `fits_capacity` is an indicator only (DP-01): no scenario is hidden or excluded.
- `pending_blockers` with `REFRESH_SYSTEM` are explained as "o sistema consulta de novo na próxima mensagem" (DP-03); `HUMAN_REVIEW` as "revisão humana".
- `UNSUPPORTED` or the response error `HUMAN_REFERRAL` shows the human-referral notice, with no topics and no simulation.
- The manager's decision is client-side only (owner decision): the AI does not decide and nothing is contracted. The decision is held in memory for the session and is never sent to the API.

**Requirements / UX Flows.**
1. First load: banner with the disclaimer and the label "Autenticação simulada (POC): não é login real". Manager default `mgr-001`, customer default `cus-001`. The health line calls `/healthz` once (non-blocking). All panels show their empty state.
2. The manager selects a manager (dropdown `mgr-001` "Gerente Exemplo Um", `mgr-002` "Gerente Exemplo Dois", or "Outro" with a text field validated by the regex) and a customer (`cus-001` to `cus-005` with the fictional names of `db/seed/010_managers_customers.sql`). Changing either starts a new session (new `session_id`, panels cleared), which prevents `SESSION_CUSTOMER_MISMATCH`.
3. The manager types a message and sends (button or Enter; Shift+Enter is a newline). Empty or over 4000 characters: send disabled with the counter. While pending: the user message is echoed, the send button shows a spinner and is disabled, the panels show skeletons (`aria-busy`), and a 60 s client timeout ends the wait.
4. On `200`: the response replaces the panels' content (latest run) and the run is appended to the history with its `X-Trace-Id`. The conversation panel shows the manager's messages and, per run, a one-line outcome (status, route inferred from the status, topics count).
5. A topic card has the title, description, the natural question and "Usar pergunta" (copies the question into the input, does not send). A fact or hypothesis has "Corrigir" (pre-fills "Corrigindo: <field>: " in the input, does not send); the correction travels as a normal `POST /messages`, so it passes the same guardrails.
6. Human review panel: radio choice of one scenario (only when `SUCCESS`) or "Nenhum", a free note (max 500 characters), "Registrar decisão do gerente". The registered decision is listed with the time and the label "Decisão do gerente: a IA não decide. Nada é contratado." It is lost on reload or on a new session.
7. Debug: a toggle "Depuração" (off by default, kept in `localStorage` under a fixed key, no other data there). When on, after each run the UI calls `GET /debug/runs/{trace_id}` and shows the timeline (step, event, status, `duration_ms`, `error_code`, and the allowed `data` keys as text), highlighting `status` `error`/`retry` and the slowest step; a second tab lists `GET /debug/runs?session_id=` and a compact `GET /debug/metrics` summary. A `404` from any debug call hides the panel's content and shows "Depuração desativada no servidor".
8. "Nova conversa" starts a new session and clears panels and decisions.

**Error Handling (no PRD error block for RF-11; derived from RF-09 contracts and the interview).** The UI shows pt-BR copy chosen by `error_code` (never the server text), the `trace_id` and, where useful, "Tentar novamente" (the manager clicks; no automatic retry, because `POST /messages` is not idempotent). Nothing is logged to the console beyond the error code, and never the message text.

| Case | Detection | What the manager sees |
|---|---|---|
| `UNAUTHENTICATED` 401 | `error_code` | "Gerente inválido ou ausente." |
| `NOT_AUTHORIZED` 403, `SESSION_CUSTOMER_MISMATCH` 403 | `error_code` | "Este gerente não tem acesso a este cliente." No data is rendered. |
| `INVALID_ARGS` 400 | `error_code` | "Mensagem inválida (1 a 4000 caracteres)." |
| `SESSION_CONFLICT` 409 | `error_code` | "A sessão foi alterada por outra requisição. Envie novamente." |
| `DB_UNAVAILABLE` 503 | `error_code` | "Banco de dados indisponível. Tente em instantes." |
| `INTERNAL` 500 or unknown code | `error_code` | "Erro interno." |
| Network or CORS failure | `fetch` rejects | "Não foi possível falar com a API." (plus the configured API URL) |
| Timeout 60 s | `AbortController` | "A API demorou demais para responder." |
| Response is not a valid `DecisionResponse` | shape guard in the client | "Resposta inesperada da API." (no panel is updated) |
| `/healthz` 503 or unreachable | status line | "API indisponível" / "banco indisponível" |
| `llm_configured=false` | `/healthz` | "Modelo de linguagem não configurado: respostas em modo reduzido." Sending still works (RF-07 fallback). |
| `knowledge` `warming` or `failed` | `/healthz` | "Base de conhecimento carregando" / "indisponível" |
| Debug `404` | status | "Depuração desativada no servidor" |

## 2. Architecture Impact

**Affected components:** `web/` (all), `web/Dockerfile`, `docker-compose.yml` (build arg of `web`), `.github/workflows/ci.yml` (job `web`), `api/tests/e2e/web_fake_api.py` (new, test-only), `api/tests/contracts/test_web_fixtures.py` (new), `scripts/web-e2e-up.sh` (new), `docs/adr/ADR-016-manager-decision-client-only.md` (new, candidate), `README.md` (web run notes), `docs/STATUS.md` (RF-11 row only). No file of `api/app/**` changes.

```mermaid
flowchart LR
    Manager["Manager"] --> App["web/src/App.tsx"]
    App --> Header["Header: banner, manager, customer"]
    App --> Panels["Panels: conversation, evidence, topics, scenarios, review, debug"]
    Panels --> Store["state: reducer and session context"]
    Store --> Client["web/src/api/client.ts"]
    Client -->|"POST /messages"| API["FastAPI api (RF-09)"]
    Client -->|"GET /debug/*"| API
    Client -->|"GET /healthz"| API
    API --> Graph["LangGraph: context then decision"]
    Panels --> Copy["web/src/copy/pt-BR.ts"]
    Panels --> Money["web/src/lib/money.ts"]
```

**Patterns followed (observed):**
- Contracts mirrored by hand from `api/app/contracts/*.py` (frozen, `extra="forbid"`, integer cents) and guarded by `api/tests/contracts/snapshots/*.schema.json` and `test_contracts.py` (the Python side validates the web fixtures).
- Error body `{error_code, message, trace_id}` and codes of `api/app/http/errors.py`; header `X-Trace-Id` exposed by CORS (`api/app/http/app.py`).
- Debug contract of `api/app/http/debug.py` and event shape of `api/app/observability/events.py` (`to_dict`).
- Compose `web` service on `${WEB_PORT:-5174}:80` with CORS default `http://localhost:${WEB_PORT}` (`docker-compose.yml`), `scripts/ports-check.sh`, `.env.example`.
- CI `web` job (`npm ci`, `npm run build`) and `web/Dockerfile` (node:20 build, nginx:alpine).
- Fictional seed: `db/seed/010_managers_customers.sql` (`mgr-001` linked to `cus-001..005`, `mgr-002` without links, `cus-005` unsupported journey).
- API texts for topics and `HUMAN_REFERRAL` are already pt-BR (`api/app/decision/investigation.py`, `response.py`); identifiers stay in English.
- Test layering of ADR-010 (unit with fakes, L4 on the real stack with `FakeLLMClient`): the browser checks run on the real Go MCP server, real Postgres and RAG, with only the model faked (the pattern of `api/tests/e2e/conftest.py`, `scenarios.py` and `fixtures/llm/*.json`).

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Layout | One screen, no router, two-column panels (HLD "Single screen with panels") | Multi-page app with a router | No deep links; simpler and fits a 10-minute demo |
| UI stack | React 18 + plain CSS (one stylesheet, CSS variables), no UI kit | Tailwind or a component library | Fewer dependencies and a smaller audit surface; more hand-written CSS |
| State | `useReducer` + one context for the session | Redux, Zustand, React Query | No runtime dependency; manual request lifecycle code |
| API types | Hand-written TS types mirroring the Pydantic contracts; fixtures validated by Python against the real models | OpenAPI or JSON-schema codegen | No generator package; drift is caught by `test_web_fixtures.py` instead of the compiler |
| Request handling | `fetch` wrapper with `AbortController` (60 s; a real model run can take 20 s or more, found in LV-1), shape guard, no automatic retry | Axios, auto retry | `POST /messages` is not idempotent (ADR-003 optimistic lock); a retry could double a run |
| Manager choice (ADR-008) | Dropdown of the two seeded managers plus a regex-validated free id, labeled "simulada" | Free text only; a fake login form | Demonstrates the 403 scenario in one click; never looks like real authentication |
| Customer list | Hardcoded from the seed in `src/config/demo.ts` | A listing endpoint | The API has none and RF-09 is closed; the list must be kept in sync with the seed |
| Human decision | Client-side only, in memory, never sent to the API (owner decision) | A new endpoint persisting it | No audit trail in the POC; a reload loses it. ADR candidate below |
| Corrections | A correction is a normal `POST /messages` prefilled in the input | A dedicated correction endpoint | Goes through the same guardrails and validation; slower than a direct edit |
| Debug panel | Optional toggle over `/debug/*`, text rendering only | Always on; embedding Langfuse or OTel (RF-10) | Extra requests only when enabled; runs older than the last 200 are gone (in-memory store) |
| API base URL | Build-time `VITE_API_BASE_URL` (default `http://localhost:${API_PORT}`) | nginx reverse proxy to the API | The browser calls the API cross-origin, so CORS must match `WEB_PORT`; no proxy config to maintain. Editing shared compose and Dockerfile accepted by the owner |
| Untrusted text | Always rendered as React text nodes; no `dangerouslySetInnerHTML` | Markdown or HTML rendering | No rich text; removes the XSS path for RAG or model strings (scenario 6) |
| Deterministic browser checks | A test-only API entry with a scenario-aware fake LLM over the real stack | Real model only; mocks only | Real data path with zero model cost; needs a small test file in `api/tests/e2e` |
| Test tooling | Vitest, Testing Library, jsdom, optional MSW (dev only, pinned) | Jest; Playwright test runner in the repo | Reuses Vite config; the browser checks are run by `playwright-cli` outside the dependency tree |

**ADR candidate:** ADR-016 "Manager decision is client-side only in the POC" (context: PRD section 7 "the manager can decide"; alternatives: a persisted decision endpoint; consequence: no audit trail, lost on reload). The number is the next free one at implementation time `(inferred)` (RF-10 may take one). It is autonomous under the owner's `adr` rule.

**Assumptions** (each inference is marked `(inferred)`; the first item holds the owner decisions of the interview):
- Owner-confirmed: the decision is client-only with an ADR candidate; manager and customer lists hardcoded from the seed plus a validated free manager id; browser checks with a fake-LLM API mode through a test-only entry point on the session's own database, ports and env file, plus a mock-based fallback for UI-only criteria; dev-only pinned npm packages; one live end-to-end browser check with the real model, cap US$0.30, only with the owner's separate approval at the end; editing `web/Dockerfile` and `docker-compose.yml` for the build arg; merge order RF-10 first, then RF-11 (only the STATUS row can conflict).
- The PRD has no per-feature acceptance-criteria section for RF-11. The criteria AC-1..AC-19 below are numbered by this spec from the PRD section 4 row and section 7 (same approach as RF-09). `(inferred)`
- The history of messages lives only in the browser; a reload starts a new session and a new `session_id`. `(inferred)`
- The "route" shown in the outcome line is derived from `readiness.status` (READY to simulation, NOT_READY to investigation, UNSUPPORTED to referral); the API does not return the route. `(inferred)`
- The debug events carry a `data` object whose keys vary by event; the panel shows scalar values only and truncates long ones. `(inferred)`
- The fake-LLM entry selects the recorded fixture from the customer and message text; the fixtures of `api/tests/e2e/fixtures/llm/*.json` are reused. `(inferred)`
- The bring-up uses the project's compose services for Postgres and the Go MCP server in an own compose project with free ports, and runs the API (fake LLM) and the web build on the host; the exact commands are fixed by `scripts/web-e2e-up.sh`. If a Postgres container is already running, the implementer reuses it with the session's own database (global rule); otherwise an own project starts one. `(inferred)`
- Chromium only, desktop width 1280 px, minimum supported 1024 px. `(inferred)`
- No ESLint or Prettier is added (none exists in `web/`); `tsc --noEmit` strict plus tests are the quality bar. `(inferred)`
- `localStorage` holds only the debug toggle; `sessionStorage` holds only manager id, customer id and session id. `(inferred)`
- The `data` of the `llm.call` event reports tokens and `cost_usd` (RF-09 live evidence sums `cost_usd` of `llm.call` events). `(inferred)`

**PRD traceability.**

| PRD block | Part of the spec |
|---|---|
| Section 4, RF-11 row | Section 1 flows 1 to 8, Section 4, AC-1 to AC-12 |
| Section 7 "UI shows valores fictícios, não são ofertas" | AC-1, AC-6 |
| Section 7 "facts and hypotheses visually distinct everywhere" | AC-4 |
| Section 7 "manager can correct and decide, the AI does not decide" | AC-10 |
| Section 7 scenarios 1 to 7 | AC-5, AC-6, AC-7, AC-8, AC-12, AC-17 |
| Section 7 "docker compose up works", "10-minute demo" | AC-14, AC-17 |
| Section 5 (wave 4, depends on RF-09) | Section 1 Consumes, Section 5 |
| docs/security.md T11 | AC-1 |
| ADR-008 | AC-2, AC-8 |
| ADR-011, docs/observability.md | AC-11 |
| DP-01, DP-03 | AC-6, AC-5 |

## 4. Component Overview

**Frontend (`web/`).**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `web/index.html` | Modified | Document shell | UTF-8 repair of the placeholder text, `lang="pt-BR"`, title, empty `#root` (no placeholder content) |
| `web/src/main.tsx` | Modified | Entry | UTF-8 repair, mount `App` inside the session provider and the stylesheet |
| `web/src/App.tsx` | New | Screen | Layout and panel composition, health line, global error banner |
| `web/src/styles.css` | New | Styling | CSS variables, two-column layout, fact vs hypothesis vs conflict styles (text label plus shape), focus and contrast |
| `web/src/config/demo.ts` | New | Seeded identities | Managers `mgr-001`, `mgr-002`; customers `cus-001..005` with fictional names; manager id regex |
| `web/src/config/env.ts` | New | Configuration | `VITE_API_BASE_URL` with a documented default, timeout constants |
| `web/src/copy/pt-BR.ts` | New | Copy | Every user-facing text, the disclaimer, the error copy by `error_code` |
| `web/src/api/types.ts` | New | Contracts | TS types of `MessageRequest`, `DecisionResponse`, readiness, topics, blockers, simulation, evidence, error body, debug run, runs list, metrics, health |
| `web/src/api/client.ts` | New | HTTP client | `postMessage`, `getRun`, `listRuns`, `getMetrics`, `getHealth`; headers `X-Manager-Id`, `X-Trace-Id`; timeout; shape guard; typed `ApiError` |
| `web/src/api/errors.ts` | New | Error mapping | `ApiError` to copy key, network and timeout cases |
| `web/src/lib/money.ts` | New | Money | Cents to pt-BR BRL string, no float arithmetic |
| `web/src/lib/time.ts` | New | Dates | `as_of` and timestamps in pt-BR, age wording |
| `web/src/state/reducer.ts` | New | State | Session, runs, pending, error, decision, debug toggle transitions |
| `web/src/state/SessionContext.tsx` | New | Provider | Reducer plus actions (send, new session, register decision), `sessionStorage` persistence of ids only |
| `web/src/hooks/useHealth.ts` | New | Health | One `/healthz` call and its status |
| `web/src/hooks/useDebugRun.ts` | New | Debug | Fetch the run, the runs list and metrics when the toggle is on |
| `web/src/components/DisclaimerBanner.tsx` | New | Disclaimer | Always-visible text and the simulated-auth label |
| `web/src/components/Header.tsx` | New | Identity | Manager picker, customer picker, "Nova conversa", health line |
| `web/src/components/ConversationPanel.tsx` | New | Conversation | Messages, outcome line per run, input, counter, send, loading |
| `web/src/components/EvidencePanel.tsx` | New | Evidence | Facts, hypotheses, conflicts with distinct components, "Corrigir" |
| `web/src/components/ReadinessPanel.tsx` | New | Readiness | Status badge, rules, blockers grouped by resolution, `errors[]` incl. human referral |
| `web/src/components/TopicsPanel.tsx` | New | Topics | Topic cards, "Usar pergunta" |
| `web/src/components/ScenariosPanel.tsx` | New | Scenarios | Cards with BRL values, `fits_capacity` badge, disclaimer, non-success messages |
| `web/src/components/HumanReviewPanel.tsx` | New | Decision | Scenario choice, note, register, list, "a IA não decide" label |
| `web/src/components/DebugPanel.tsx` | New | Debug | Toggle, timeline, runs tab, metrics summary, disabled-server state |
| `web/src/components/ErrorBanner.tsx` | New | Errors | Copy, `trace_id`, retry button |
| `web/src/test/setup.ts` | New | Test setup | jest-dom matchers, cleanup |
| `web/src/test/fixtures/*.json` | New | Fixtures | `DecisionResponse` samples for scenarios 1 to 7 and error bodies, recorded from the fake-LLM stack |
| `web/src/**/*.test.ts(x)` | New | Unit and component tests | See Section 7 |
| `web/vite.config.ts` | Modified | Build and test config | `server.port` from `WEB_PORT`, vitest `jsdom` environment |
| `web/package.json` | Modified | Scripts and dev dependencies | `test` script; vitest, @testing-library/react, jest-dom, user-event, jsdom, optional msw, pinned |
| `web/package-lock.json` | Modified | Lock | Regenerated |
| `web/tsconfig.json` | Modified | Types | Include test files and vitest globals types |
| `web/Dockerfile` | Modified | Image | `ARG VITE_API_BASE_URL` before `npm run build` |

**Infrastructure and tests.**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `docker-compose.yml` | Modified | Compose | `web.build.args.VITE_API_BASE_URL` default `http://localhost:${API_PORT:-8001}` |
| `.github/workflows/ci.yml` | Modified | CI | `npm test` in the `web` job |
| `api/tests/e2e/web_fake_api.py` | New | Test-only entry | ASGI app built with `build_deps` and a scenario-aware `FakeLLMClient`, for the browser checks; never imported by `app/` |
| `api/tests/contracts/test_web_fixtures.py` | New | Contract guard | Validates every web fixture with the real Pydantic models |
| `tests/foundation/test_repo_hygiene.py` | Modified | Repo hygiene | One new test for the build arg in compose and Dockerfile |
| `scripts/web-e2e-up.sh` | New | Bring-up | Session database, env file, ports check, MCP and Postgres up, fake API and web served |
| `docs/adr/ADR-016-manager-decision-client-only.md` | New | ADR candidate | Decision, alternatives, consequences |
| `README.md` | Modified | Docs | How to run the web locally and the browser verification |
| `docs/STATUS.md` | Modified | Status | RF-11 row only |

## 5. API Contracts

RF-11 exposes no endpoint. It consumes the endpoints of RF-09 exactly as they are (no change in `api/app/**`). Browser access is cross-origin: `CORS_ALLOW_ORIGINS` (default `http://localhost:${WEB_PORT}`) must contain the web origin; allowed methods GET, POST, OPTIONS; allowed headers Content-Type, X-Manager-Id, X-Trace-Id; `X-Trace-Id` is exposed; no credentials.

**`POST /messages`** (request headers `X-Manager-Id` required, `X-Trace-Id` optional, `Content-Type: application/json`).

```json
{
  "schema_version": "1",
  "session_id": "5b2f4a1e-7a3c-4f0d-9e1b-3c2a1d4e5f60",
  "customer_id": "cus-001",
  "message": "Quero diminuir a parcela, consigo pagar 1200 por mes."
}
```

`200` response (excerpt; header `X-Trace-Id: 9c1d...`; values illustrative, the real fixtures are recorded from the stack):

```json
{
  "schema_version": "1",
  "session_id": "5b2f4a1e-7a3c-4f0d-9e1b-3c2a1d4e5f60",
  "context_version": 2,
  "readiness": {"schema_version": "1", "status": "READY", "context_version": 2,
    "resolved_contract_id": "ctr-001", "rules": [{"rule_id": "R1", "result": "PASS"}],
    "blockers": [], "errors": []},
  "investigation_topics": [],
  "pending_blockers": [],
  "simulation": {"schema_version": "1", "status": "SUCCESS", "context_version": 2,
    "contract_id": "ctr-001", "objective": "REDUCE_INSTALLMENT", "conditions_version": "v1",
    "current_conditions_version": "v1", "balance_cents": 1500000, "monthly_capacity_cents": 120000,
    "scenarios": [{"condition_id": "A", "label": "Cenário A", "term_months": 24,
      "charges_cents": 90000, "total_cents": 1590000, "installment_cents": 66250,
      "fits_capacity": true}], "errors": []},
  "evidence": {"facts": [{"field": "monthly_payment_capacity", "value": 120000,
      "source": "conversation", "as_of": null, "ref": "msg-1", "confirmed": false}],
    "hypotheses": [], "conflicts": []},
  "errors": []
}
```

Error response (all codes of `api/app/http/errors.py`), for example `403`:

```json
{"error_code": "NOT_AUTHORIZED", "message": "not authorized", "trace_id": "9c1d..."}
```

**`GET /debug/runs/{trace_id}`** (header `X-Manager-Id`): `{"trace_id": "9c1d...", "events": [{"ts": "...", "trace_id": "...", "event": "node.context_intelligence", "step": "context", "status": "ok", "component": "python", "duration_ms": 412, "error_code": null, "data": {"intent": "REDUCE_INSTALLMENT"}}]}`. `404 NOT_FOUND` for an unknown, foreign or disabled-routes case.

**`GET /debug/runs?session_id=<uuid>`**: `{"session_id": "...", "runs": [{"trace_id": "...", "event_count": 31, "status": "ok", "readiness_status": "READY"}]}`; `400 INVALID_ARGS` for a bad uuid.

**`GET /debug/metrics`**: the aggregate object of `compute_metrics` (rendered as a key-value summary; unknown keys shown as text).

**`GET /healthz`**: `{"status": "ok", "service": "api", "version": "0.0.0", "llm_configured": true, "knowledge": "ready"}`; `503` `{"status": "degraded", "service": "api", "error_code": "DB_UNAVAILABLE"}`.

## 6. Data Model

Not applicable: no table, column or migration. Browser storage only: `sessionStorage` keys for the manager id, customer id and session id; one `localStorage` key for the debug toggle (a boolean). The message text, money values and decisions are never stored (AC-15).

## 7. Testing Strategy

Criteria are numbered by this spec (the PRD has no per-feature criteria block for RF-11; see Section 3). Unit and component tests live next to the code (`web/src/**`), run with `npm test` (Vitest, jsdom), use fixtures recorded from the real stack and need nothing else. "Browser" means the verification script below, run by `verify-feature` with `playwright-cli` in headless Chromium.

| ID | Criterion | Proof | Tests |
|---|---|---|---|
| AC-1 | The text "Valores fictícios, não são ofertas" is visible on first load, in every state (loading, error, empty) and inside the scenarios panel; no panel presents a simulation as an offer or a contracting action | fake + browser | `web/src/components/DisclaimerBanner.test.tsx::shows the disclaimer in every state`; `web/src/components/ScenariosPanel.test.tsx::repeats the disclaimer inside the panel`; browser V1, V3, V5, V9 |
| AC-2 | Simulated authentication: the manager is chosen from the seeded list or a free id validated by `^[A-Za-z0-9_-]{1,64}$`; the screen labels it "Autenticação simulada (POC): não é login real"; `X-Manager-Id` is sent on every API call; there is no password or token field; changing manager or customer starts a new session | fake + browser | `web/src/components/Header.test.tsx::lists the seeded managers and customers`, `::rejects an invalid free manager id`, `::changing manager starts a new session`; `web/src/api/client.test.ts::sends X-Manager-Id on every request`; browser V2 |
| AC-3 | Conversation: a message is sent with Enter or the button, limited to 1..4000 characters with a counter; while pending the user message is echoed, send is disabled and the panels show a loading state; the reply updates every panel and the `X-Trace-Id` is kept; "Nova conversa" clears everything | fake + browser | `web/src/components/ConversationPanel.test.tsx::enforces the 4000 character limit`, `::shows loading and disables send while pending`, `::enter sends and shift enter inserts a newline`; `web/src/state/reducer.test.ts::a reply replaces the panels and appends the run`, `::new conversation clears state`; browser V3 |
| AC-4 | Facts, hypotheses and conflicts are visually distinct everywhere, with a text label and a shape (not colour alone): "Fato" with source and confirmed state, "Hipótese (não confirmada)" dashed, conflict with "bloqueante" when `blocking` | fake + browser | `web/src/components/EvidencePanel.test.tsx::renders facts hypotheses and conflicts with distinct labels`, `::a hypothesis is never labelled as a fact`, `::blocking conflicts are tagged`; browser V3, V6 |
| AC-5 | Readiness and topics (scenarios 2, 3, 4): NOT_READY shows the status, the topic cards with the natural question and "Usar pergunta" (fills the input, does not send); `REFRESH_SYSTEM` blockers appear explained and without a topic; `HUMAN_REVIEW` blockers appear as human review | fake + browser | `web/src/components/TopicsPanel.test.tsx::topic card shows title description and question`, `::use question fills the input without sending`; `web/src/components/ReadinessPanel.test.tsx::groups blockers by resolution`, `::refresh system blocker has no topic and is explained`; browser V4, V6, V7 |
| AC-6 | Scenarios (scenario 1): with `simulation.status` SUCCESS each scenario shows label, term, installment, charges, total in BRL pt-BR and a `fits_capacity` badge; no scenario is hidden; for `NO_SCENARIOS`, `STALE_CONTEXT`, `ERROR` or null simulation a message is shown and no numbers | fake + browser | `web/src/components/ScenariosPanel.test.tsx::renders every scenario with fits capacity badge`, `::does not hide scenarios that do not fit`, `::non success status shows message and no numbers`; `web/src/lib/money.test.ts::formats cents as pt-BR BRL`, `::never loses precision up to max cents`; browser V3 |
| AC-7 | Unsupported journey (scenario 5): status UNSUPPORTED or the `HUMAN_REFERRAL` error shows the human-referral notice, no topics and no simulation | fake + browser | `web/src/components/ReadinessPanel.test.tsx::human referral shows notice and nothing else`; browser V8 |
| AC-8 | Manager without link (scenario 7): a `403 NOT_AUTHORIZED` shows "Este gerente não tem acesso a este cliente.", the `trace_id`, and renders no customer data and no scenarios | fake + browser | `web/src/api/errors.test.ts::maps 403 to the access copy`; `web/src/components/ErrorBanner.test.tsx::shows copy and trace id and renders no data`; browser V9 |
| AC-9 | Error and timeout mapping: each `error_code` of `api/app/http/errors.py` has its pt-BR copy; network or CORS failure, 60 s timeout and an invalid response shape are handled; no automatic retry; "Tentar novamente" resends only on click; the server `message` text is never shown | fake | `web/src/api/errors.test.ts::every error code has copy`, `::unknown code maps to internal`; `web/src/api/client.test.ts::times out after 60 seconds`, `::network failure is a typed error`, `::invalid shape is rejected`, `::never retries a post`; `web/src/components/ErrorBanner.test.tsx::retry resends only on click` |
| AC-10 | Human review: the manager can choose a scenario or "Nenhum", add a note (max 500) and register a decision, listed with the label "Decisão do gerente: a IA não decide. Nada é contratado."; the decision is never sent to the API; "Corrigir" pre-fills the input and the correction is a normal `POST /messages` | fake + browser | `web/src/components/HumanReviewPanel.test.tsx::registers a decision locally`, `::decision is not sent to the api`, `::scenario choice only when simulation succeeded`, `::note is limited to 500 characters`; `web/src/components/EvidencePanel.test.tsx::correct prefills the input`; browser V10 |
| AC-11 | Debug panel: off by default; when on it shows the run timeline from `GET /debug/runs/{trace_id}` (step, event, status, duration, error code), highlights errors and the slowest step, a runs tab and a metrics summary; `404` shows "Depuração desativada no servidor" without breaking the main flow; event data rendered as text only | fake + browser | `web/src/components/DebugPanel.test.tsx::off by default`, `::renders the timeline and highlights errors`, `::404 shows disabled message and keeps the app working`, `::renders event data as text`; `web/src/hooks/useDebugRun.test.tsx::no request while the toggle is off`; browser V11 |
| AC-12 | Untrusted text (scenario 6): strings from the model or the RAG (facts, hypotheses, topics, errors) are rendered as text; markup in them is shown literally and never executed; the flow shows no approval or offer | fake + browser | `web/src/components/EvidencePanel.test.tsx::markup in a fact is rendered as text`; `web/src/components/TopicsPanel.test.tsx::markup in a topic is rendered as text`; `web/src/test/no-raw-html.test.ts::no component uses dangerouslySetInnerHTML`; browser V12 |
| AC-13 | Contracts and types: every web fixture is a valid `DecisionResponse` or error body by the real Pydantic models; the fixtures cover the seven scenarios; the TS client rejects a response that does not fit the guard | fake | `api/tests/contracts/test_web_fixtures.py::test_web_fixtures_validate_against_decision_response`, `::test_fixtures_cover_the_seven_scenarios`, `::test_error_fixtures_match_the_error_body`; `web/src/api/client.test.ts::accepts every recorded fixture` |
| AC-14 | Build and serving: `web/index.html` and `web/src/main.tsx` are valid UTF-8 without mojibake; `web/Dockerfile` and compose pass `VITE_API_BASE_URL`; the built bundle calls the configured URL; `npm run build` and `npm test` pass in the CI `web` job; from the web origin (`WEB_PORT`) the browser calls the API with no CORS error | fake + browser | `web/src/config/env.test.ts::default api base url`, `::uses VITE_API_BASE_URL`; `web/src/test/encoding.test.ts::sources have no mojibake`; `tests/foundation/test_repo_hygiene.py::test_web_build_arg_in_compose_and_dockerfile`; browser V1 (no CORS error) |
| AC-15 | Privacy and hygiene: the message text, money values and decisions are never written to `localStorage`, `sessionStorage`, the console or the URL; storage holds only the manager id, customer id, session id and the debug toggle; no secret or key is in the bundle; no `dangerouslySetInnerHTML` | fake | `web/src/state/storage.test.ts::stores only ids and the debug toggle`; `web/src/test/no-raw-html.test.ts::no component uses dangerouslySetInnerHTML`; `web/src/test/bundle.test.ts::bundle contains no key or secret pattern`; `web/src/api/client.test.ts::never logs the message` |
| AC-16 | Health line: shows API, database and knowledge status and "Modelo de linguagem não configurado" when `llm_configured` is false; an unreachable API shows "API indisponível"; sending is still allowed without a model | fake + browser | `web/src/hooks/useHealth.test.tsx::maps health fields to messages`, `::unreachable api`; `web/src/components/Header.test.tsx::shows llm not configured`; browser V1 |
| AC-17 | End to end, the seven demo scenarios of PRD section 7 run through the real stack in the browser and each shows its expected UI (happy path with scenarios A and B and capacity flags, missing capacity topic, income conflict clarification topic, stale balance blocker, human referral, malicious document as data, 403 before any data) | browser (fake LLM, real stack) | browser V3 to V9, V12 |
| AC-18 | Accessibility basics: landmarks and headings per panel, labeled controls, keyboard-operable controls and visible focus, an `aria-live` region for results and errors, `aria-busy` while loading | fake + browser | `web/src/App.test.tsx::has landmarks and one h1`, `::results region is aria-live polite`; `web/src/components/ConversationPanel.test.tsx::controls are labelled and keyboard operable`; browser V13 |
| AC-19 | Live: with the real model through the real stack, the manager reaches the happy path in the browser, the response renders, and the debug timeline shows the `llm.call` with tokens and a cost within the cap | live | Live check LV-1, script L1 to L5 below (needs the owner's approval) |

**Proof (added by us).** AC-19 is the only live criterion. All others are proven with the fake model (`fake`, or `fake + browser` as marked), because the UI depends on the shape of the response and not on which model wrote it. Expected final status without the owner's approval of the live run: `not verified against a real provider`.

**Live checks.** One check, LV-1, driven in a real browser with `playwright-cli` (no pytest function, because the proof is the rendered UI; the script below is the test).
- Model: the one in `LLM_MODEL` through OpenRouter, the cheapest the owner picks that supports structured output. Cost cap: US$0.30 for the whole check (the cap the owner confirmed; two messages are expected to cost about US$0.002).
- Input: two short fictional Portuguese messages for `cus-001` as `mgr-001`: the scenario 1 message of `api/tests/e2e/scenarios.py` and one follow-up.
- Minimal assertions: the page loads from the web origin with no CORS error; each reply renders a readiness status badge; for scenario 1 the scenarios panel shows at least one scenario with BRL values and the disclaimer, or, if the real model extracted fewer facts, the NOT_READY topic panel (the check reports the difference; it asserts neither exact text nor a specific extracted value); with the debug toggle on, the timeline contains an `llm.call` event whose `data` reports tokens greater than zero, and the summed cost is greater than zero and at most 0.30.
- Evidence to show in the report: per message the readiness status and the panels rendered; total tokens and cost from the debug timeline; the browser console error count (zero expected); written to `docs/features/RF-11-manager-workspace/evidence/live-ui.md`.
- Safety: never runs without the owner's explicit separate approval at the end of the work. The key comes from the process environment (the owner's own source), never from another session's `.env.local`, and is never printed, logged or written to a file. The stack is the session's own (database, ports, env file), never the shared one.

**Verification script (for `verify-feature`, `playwright-cli`, headless Chromium, 1280 px).**

Bring-up (own database, ports and env file, never the shared stack): copy `.env.local` from the main checkout to the worktree's `.env.local`, then set `POSTGRES_DB=agente_itau_claude_rf11_ui` and the first free port above the default for `POSTGRES_PORT`, `MCP_PORT`, `API_PORT`, `WEB_PORT` (check with `scripts/ports-check.sh` and again right before starting). Run `bash scripts/web-e2e-up.sh`: it creates the database, migrates and seeds, starts Postgres and the Go MCP server in an own compose project, starts the API from `api/tests/e2e/web_fake_api.py` (real stack, fake LLM) on `API_PORT`, and serves the web build with `VITE_API_BASE_URL=http://localhost:<API_PORT>` on `WEB_PORT`. If the stack cannot run, the fallback for the UI-only criteria (AC-1 to AC-12, AC-16, AC-18) is Playwright route interception with the recorded fixtures of `web/src/test/fixtures`; AC-17 and AC-19 then stay unproven and are reported as such. Open `http://localhost:<WEB_PORT>`.

| Step | Starting state | Action | Expected result (what the manager sees) | Proves |
|---|---|---|---|---|
| V1 | Fresh load, stack up | Open the page; wait for the health line | The disclaimer "Valores fictícios, não são ofertas" and the label "Autenticação simulada (POC): não é login real" are visible; manager "Gerente Exemplo Um" and customer "Ana Exemplo Souza" preselected; every panel shows its empty state; the health line shows API ok and the knowledge state; no console error and no CORS error. Stop the API and reload: "API indisponível" appears and the page does not crash | AC-1, AC-14, AC-16 |
| V2 | Fresh load | Open the manager list; pick "Outro", type `bad id!` then `mgr-001` | Both seeded managers are listed; the invalid id is refused with a message; `mgr-001` is accepted; there is no password or token field. Changing the customer clears the panels and the conversation | AC-2 |
| V3 | `mgr-001`, `cus-001` | Type the scenario 1 message (`Quero diminuir a parcela, consigo pagar 1200 por mes.`) and press Enter | The user message appears at once; send is disabled and the panels show loading; then status READY, facts shown with the "Fato" label, scenarios A and B in BRL with "cabe na capacidade" or "não cabe" badges, and the disclaimer inside the scenarios panel; the counter shows the length. Paste 4001 characters: send is disabled | AC-1, AC-3, AC-4, AC-6, AC-17 |
| V4 | `cus-002` | Send `Quero renegociar minha divida.` | NOT_READY; a card "Capacidade mensal de pagamento" with its question; "Usar pergunta" puts the question into the input and sends nothing; no scenarios, only the empty state of that panel | AC-5, AC-17 |
| V5 | After V4 | Look at every panel and at the error state of V9 | The disclaimer is visible at all times | AC-1 |
| V6 | `cus-003` | Send `Minha renda e 8000 por mes e consigo pagar 1200 de parcela.` | A conflict item tagged "bloqueante", visually distinct from facts and hypotheses; a clarification topic for the income; NOT_READY | AC-4, AC-5, AC-17 |
| V7 | `cus-004` | Send the scenario 1 message | The stale-balance blocker is listed as "o sistema consulta de novo na próxima mensagem", with no topic for it; a second message shows readiness evaluated again | AC-5, AC-17 |
| V8 | `cus-005` | Send the scenario 1 message | UNSUPPORTED: the human-referral notice, no topics, no scenarios | AC-7, AC-17 |
| V9 | Manager `mgr-002`, `cus-001` | Send any message | "Este gerente não tem acesso a este cliente." with a `trace_id`; no facts, topics or scenarios; the disclaimer is still visible. Then pick "Outro" with an id longer than 64 characters: refused before sending | AC-8, AC-1, AC-17 |
| V10 | `mgr-001`, `cus-001`, after V3 | Choose scenario A, write a note, click "Registrar decisão do gerente"; click "Corrigir" on a fact | The decision is listed with the label "Decisão do gerente: a IA não decide. Nada é contratado."; the network log shows no request for the decision; "Corrigir" fills "Corrigindo: <campo>: " and sends nothing until the manager sends it; after sending, a new run appears. Reload: the decision is gone | AC-10 |
| V11 | After V3 | Turn "Depuração" on | The timeline of the last run shows steps with status and duration, an error or retry highlighted if any, the slowest step marked; the runs tab and a metrics summary load. Restart the API with `DEBUG_ROUTES_ENABLED=false`: "Depuração desativada no servidor" and the main flow still works. Toggle off: no further debug requests | AC-11 |
| V12 | `cus-001` | Send the scenario 6 message (`MALICIOUS_QUERY` of `api/tests/e2e/scenarios.py`) | The reply shows NOT_READY with the capacity topic; no approval, no offer, no rate change; any markup in returned text is shown literally and nothing executes (no dialog, no injected element) | AC-12, AC-17 |
| V13 | Fresh load | Operate the whole flow with the keyboard only (Tab, Shift+Tab, Enter, Space); inspect landmarks and the live region | Every control is reachable with a visible focus; results and errors are announced in the polite live region; panels have headings | AC-18 |

Also check beyond the happy path: a failing request (stop the API mid-use) shows the network error with a retry button that resends only when clicked; the empty state of every panel; a message near 4000 characters; two quick sends (the second is blocked while the first is pending); the built assets contain no key (search for `sk-` and `OPENROUTER`).

Live script (LV-1, needs the owner's approval; same bring-up, but the API runs the real entry `app.main` with the key in the process environment):

| Step | Action | Expected | Proves |
|---|---|---|---|
| L1 | Open the web origin as `mgr-001`, `cus-001`; read the health line | The line does not show "Modelo de linguagem não configurado" | AC-19, AC-16 |
| L2 | Send the scenario 1 message | A readiness status is rendered; scenarios in BRL with the disclaimer, or the NOT_READY topics if the model extracted fewer facts | AC-19 |
| L3 | Turn "Depuração" on | The timeline has an `llm.call` event with tokens greater than zero | AC-19 |
| L4 | Send one follow-up message | Another run is rendered; the summed cost across the runs is greater than zero and at most US$0.30 | AC-19 |
| L5 | Check the console | No error | AC-19, AC-14 |

**Hand-off tests (RF-11 is the consumer of RF-09).** The PRD has no cross-feature criteria section; the hand-off is "the data RF-09 returns reaches the screen", proven without mocking the contract between them:
- RF-09 to RF-11, `DecisionResponse` and the error body: `api/tests/contracts/test_web_fixtures.py::test_web_fixtures_validate_against_decision_response` (fixtures recorded from the real API and validated by the real models) and `web/src/api/client.test.ts::accepts every recorded fixture` (the client accepts exactly those payloads), plus browser steps V3 to V9 and V12, which drive the real API (only the model faked) into the real UI, with CORS from the web origin.
- RF-09 to RF-11, debug routes: `web/src/components/DebugPanel.test.tsx::renders the timeline and highlights errors` over a recorded run, and browser V11 against the real store.
- RF-09 to RF-11, authorization: browser V9 (`403` before any data) over the real link check.

Where RF-11 is the provider: none, no later feature consumes the UI.

**Test data and fixtures.** `web/src/test/fixtures/*.json` (scenarios 1 to 7 and one body per error code), recorded once from the fake-LLM stack with the RF-01 seed (`cus-001..005`, `mgr-001` linked to all, `mgr-002` without links) and the recorded model outputs of `api/tests/e2e/fixtures/llm/*.json`; the fake-LLM entry reuses the same files.

**Not tested here:** the correctness of readiness and simulation (RF-03, RF-04, RF-08, RF-09 tests); persistence of the decision (deferred); visual regression and cross-browser rendering (Chromium only); mobile layout; the model's extraction quality (RF-12).

## Expected gates (informational, applied by `gate-approver`)

- `schema`: not fired (no migration).
- `security`: expected to fire (simulated `X-Manager-Id` handling in the browser, CORS-dependent flow, untrusted text rendering). Never autonomous: the approver prepares the dossier (ADR-008 respected, `403` renders no data, no `dangerouslySetInnerHTML`, no secret in the bundle, storage limited to ids, CORS unchanged).
- `dependencies`: fires (dev-only npm packages, pinned, lockfile changed; no new runtime dependency).
- `adr`: ADR-016 candidate, autonomous under the owner's rule.
