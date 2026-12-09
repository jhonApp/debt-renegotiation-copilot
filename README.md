# Debt Renegotiation Copilot

Proof of concept of a decision-support agent for bank managers renegotiating individual debts. A Go MCP server exposes read-only customer tools, a Python agent (FastAPI + LangGraph) orchestrates a context worker and a deterministic decision worker, and a React UI presents the result.

> **Disclaimer.** This is a study project. All data is fictional. It does not contract, approve or move money, and it is not affiliated with any financial institution.

Start with [docs/README.md](docs/README.md). Feature status is in [docs/STATUS.md](docs/STATUS.md).

## Run locally

```bash
cp .env.example .env.local   # edit ports and passwords
make up                      # build, migrate, seed
make check                   # Python and Go tests
```

Requires Docker, `make` and a POSIX shell.

## Web (Manager Workspace)

`make up` serves the UI on `WEB_PORT` (default 5174). The browser calls the API directly, so the URL is fixed at build time by `VITE_API_BASE_URL` (default `http://localhost:${API_PORT}`) and `CORS_ALLOW_ORIGINS` must contain the web origin (default `http://localhost:${WEB_PORT}`).

```bash
cd web && npm ci
npm test            # Vitest + Testing Library (jsdom), no server needed
npm run build       # tsc --noEmit (strict) + vite build
WEB_PORT=5175 npm run dev
```

Browser checks without a model key: `bash scripts/web-e2e-up.sh` starts, on the ports and database of `.env.local`, the Go MCP server, the API with a scenario-aware fake model (`api/tests/e2e/web_fake_api.py`, real stack, no cost) and the web build; `bash scripts/web-e2e-up.sh down` stops them. The verification script is in section 7 of [the spec](docs/features/RF-11-manager-workspace/spec.md). The manager's decision is client-side only ([ADR-016](docs/adr/ADR-016-manager-decision-client-only.md)).

Visual redesign (RF-13): the screen follows the Manager Workspace design system (tokens in `web/src/styles/tokens.css`, self-hosted Hanken Grotesk in `web/public/fonts`, [ADR-017](docs/adr/ADR-017-design-tokens-plain-css-self-hosted-font.md)). To verify it, bring the stack up as above on your own ports and database, then run the `playwright-cli` scripts of [the evidence folder](docs/features/RF-13-manager-workspace-redesign/evidence/NOTES.md) (`playwright-cli run-code --filename=script-1-states.js`, then the other two) at 1440 and 1024 wide; they capture the screenshots and measure layout, fonts, contrast and focus rings.

