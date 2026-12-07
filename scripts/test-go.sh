#!/usr/bin/env bash
# Runs the Go tests in a golang container (no local Go needed) on the compose network,
# so integration tests can reach this session's Postgres with the read-only role.
set -euo pipefail
cd "$(dirname "$0")/.."
ENV_FILE="${ENV_FILE:-.env.local}"
set -a; . "./$ENV_FILE"; set +a
SRC="$(pwd -W 2>/dev/null || pwd)/mcp-server"
MSYS_NO_PATHCONV=1 docker run --rm \
  --network debt-renegotiation-copilot_default \
  -v "$SRC:/src" -v debt-renegotiation-copilot-gomod:/go/pkg/mod -w /src \
  -e "DATABASE_URL=postgresql://mcp_ro:${MCP_DB_PASSWORD}@postgres:5432/${POSTGRES_DB}" \
  -e "DB_TIMEOUT_S=${DB_TIMEOUT_S:-5}" \
  golang:1.25 sh -c "go vet ./... && go test -tags integration -count=1 ./... $*"
