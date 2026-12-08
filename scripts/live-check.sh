#!/usr/bin/env bash
# `make live` (ADR-010, L5): one live test against a real model provider. It costs money, so it
# refuses to run unless the key, the model and the owner's approval are in the process
# environment. Values are never printed.
set -euo pipefail
cd "$(dirname "$0")/.."
missing=()
[ -n "${OPENROUTER_API_KEY:-}" ] || missing+=("OPENROUTER_API_KEY")
[ -n "${LLM_MODEL:-}" ] || missing+=("LLM_MODEL")
[ "${LIVE_APPROVED:-}" = "1" ] || missing+=("LIVE_APPROVED=1")
if [ "${#missing[@]}" -gt 0 ]; then
  echo "make live refuses to run: set in the process environment: ${missing[*]}"
  exit 1
fi
cd api && uv run pytest tests/e2e/test_demo_scenarios_live.py -q -m live
