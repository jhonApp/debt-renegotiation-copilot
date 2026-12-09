#!/usr/bin/env bash
# Brings up the stack for the browser checks of RF-11 on this session's own database and ports:
# migrated and seeded Postgres database, a Go MCP server container, the API with the scenario-aware
# fake model (api/tests/e2e/web_fake_api.py) and the web build. The model never costs anything and
# no key is read: OPENROUTER_API_KEY is unset for the API process.
#
#   bash scripts/web-e2e-up.sh [up|down]      ENV_FILE=.env.local by default
#
# Postgres is the one already running on POSTGRES_PORT (the compose project's container); the
# database POSTGRES_DB is created in it by db/migrate.sh. Never point this at a shared database.
set -euo pipefail
cd "$(dirname "$0")/.."
ENV_FILE="${ENV_FILE:-.env.local}"
ACTION="${1:-up}"
set -a; . "./$ENV_FILE"; set +a
unset OPENROUTER_API_KEY
export WEB_E2E_FAKE_LLM=1  # explicit opt-in required by api/tests/e2e/web_fake_api.py
RUN_DIR="${WEB_E2E_DIR:-${TMPDIR:-/tmp}/web-e2e-${POSTGRES_DB}}"
MCP_NAME="web-e2e-mcp-${POSTGRES_DB}"
mkdir -p "$RUN_DIR"

port_free() { ! (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
wait_http() { # url, seconds
  for _ in $(seq 1 "$2"); do curl -fs -m 2 "$1" >/dev/null 2>&1 && return 0; sleep 1; done
  echo "timeout waiting for $1"; return 1
}

stop_pid() {
  if [ -f "$RUN_DIR/$1.pid" ]; then
    kill "$(cat "$RUN_DIR/$1.pid")" 2>/dev/null || true
    rm -f "$RUN_DIR/$1.pid"
  fi
}

if [ "$ACTION" = "down" ]; then
  stop_pid api; stop_pid web
  docker rm -f "$MCP_NAME" >/dev/null 2>&1 || true
  echo "stopped"; exit 0
fi

bash scripts/ports-check.sh
for var in MCP_PORT API_PORT WEB_PORT; do
  port_free "${!var}" || { echo "Port ${!var} ($var) is in use: pick another in $ENV_FILE."; exit 1; }
done

bash db/migrate.sh
bash db/seed.sh

docker rm -f "$MCP_NAME" >/dev/null 2>&1 || true
docker run -d --name "$MCP_NAME" -p "${MCP_PORT}:8081" \
  -e "DATABASE_URL=postgresql://mcp_ro:${MCP_DB_PASSWORD}@host.docker.internal:${POSTGRES_PORT}/${POSTGRES_DB}" \
  -e MCP_INTERNAL_PORT=8081 -e "BALANCE_MAX_AGE_HOURS=${BALANCE_MAX_AGE_HOURS:-24}" \
  "${MCP_IMAGE:-debt-renegotiation-copilot-mcp-server}" >/dev/null
wait_http "http://localhost:${MCP_PORT}/healthz" 30

(cd api && nohup uv run --frozen python -m tests.e2e.web_fake_api \
  >"$RUN_DIR/api.log" 2>&1 & echo $! >"$RUN_DIR/api.pid")
wait_http "http://localhost:${API_PORT}/healthz" 120

(cd web && VITE_API_BASE_URL="http://localhost:${API_PORT}" npm run build >"$RUN_DIR/web-build.log" 2>&1)
(cd web && nohup npx vite preview --host 127.0.0.1 --port "$WEB_PORT" --strictPort \
  >"$RUN_DIR/web.log" 2>&1 & echo $! >"$RUN_DIR/web.pid")
wait_http "http://localhost:${WEB_PORT}/" 30
echo "web http://localhost:${WEB_PORT}  api http://localhost:${API_PORT}  logs in $RUN_DIR"
