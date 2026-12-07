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
