#!/usr/bin/env bash
# Applies db/migrations/*.sql in order, one transaction per file, tracked in schema_migrations.
set -euo pipefail
cd "$(dirname "$0")/.."
ENV_FILE="${ENV_FILE:-.env.local}"
set -a; . "./$ENV_FILE"; set +a
DC=(docker compose --env-file "$ENV_FILE")
PSQL=("${DC[@]}" exec -T postgres psql -U "$POSTGRES_USER" -v ON_ERROR_STOP=1 -q)

# Make sure this session's database exists (the container only creates it on first init).
if ! "${PSQL[@]}" -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname='$POSTGRES_DB'" | grep -q 1; then
  "${PSQL[@]}" -d postgres -c "CREATE DATABASE \"$POSTGRES_DB\""
fi

"${PSQL[@]}" -d "$POSTGRES_DB" -c "CREATE EXTENSION IF NOT EXISTS vector; CREATE TABLE IF NOT EXISTS schema_migrations (filename TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"

for f in db/migrations/*.sql; do
  name="$(basename "$f")"
  done_already="$("${PSQL[@]}" -d "$POSTGRES_DB" -Atc "SELECT 1 FROM schema_migrations WHERE filename='$name'")"
  if [ -n "$done_already" ]; then echo "skip   $name"; continue; fi
  echo "apply  $name"
  { cat "$f"; printf "\nINSERT INTO schema_migrations (filename) VALUES ('%s');\n" "$name"; } |
    "${PSQL[@]}" -d "$POSTGRES_DB" --single-transaction -v mcp_pw="$MCP_DB_PASSWORD" -v app_pw="$APP_DB_PASSWORD" -f -
done
echo "migrations done"
