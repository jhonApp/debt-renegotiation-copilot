#!/usr/bin/env bash
# Fails when a configured host port is in use by a container that is not ours.
set -euo pipefail
ENV_FILE="${ENV_FILE:-.env.local}"
set -a; . "./$ENV_FILE"; set +a
busy=0
for var in POSTGRES_PORT MCP_PORT API_PORT WEB_PORT; do
  port="${!var}"
  owner="$(docker ps --filter "publish=$port" --format '{{.Names}} {{.Label "com.docker.compose.project"}}')"
  if [ -n "$owner" ] && ! grep -q 'debt-renegotiation-copilot$' <<<"$owner"; then
    echo "Port $port ($var) is used by: $owner. Change $var in $ENV_FILE."
    busy=1
  fi
done
exit $busy
