#!/usr/bin/env bash
# Idempotent: every seed file uses upserts.
set -euo pipefail
cd "$(dirname "$0")/.."
ENV_FILE="${ENV_FILE:-.env.local}"
set -a; . "./$ENV_FILE"; set +a
for f in db/seed/*.sql; do
  echo "seed   $(basename "$f")"
  docker compose --env-file "$ENV_FILE" exec -T postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -q --single-transaction -f - < "$f"
done
echo "seed done"
