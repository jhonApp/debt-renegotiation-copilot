# Gate approval: FIX-observability-compose (wire the optional RF-10 adapters into docker compose)

## Run 2: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 05efaea, branch fix/observability-compose-wiring, base 5dd61fa (merge-base with main)
Run count for this diff hash: 2 (the cap does not apply: a matching owner-approvals line exists that run 1 did not see)
Note: small fix with no spec.md and no status-file row; the status check was not applicable. Working tree before the run: only `docs/features/FIX-observability-compose/` (the untracked gate-approval.md) in `git status --porcelain`.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | .env.example docker-compose.yml api/Dockerfile | aaf8da1522ca487868b9acd9d99e0450b642b2fe7696e3847b5b7ffc93429a62 | approved | owner line | owner (owner-approvals file, 2026-12-09, hash matched) |
| dependencies | no | api/pyproject.toml, api/uv.lock, web/package*.json unchanged | - | not fired | - | - |
| schema | no | no migration or .sql | - | not fired | - | - |
| adr | no | no file under docs/adr | - | not fired | - | - |
| architecture-contract | no | no architecture-test config changed | - | not fired | - | - |

### Evidence
- Changed files (`git diff --name-only 5dd61fa..HEAD`): .env.example, api/Dockerfile, docker-compose.yml, docs/observability.md, tests/foundation/test_repo_hygiene.py. Same set as run 1; HEAD unchanged (05efaea).
- Recomputed `git diff 5dd61fa..HEAD -- .env.example docker-compose.yml api/Dockerfile | sha256sum` = aaf8da1522ca487868b9acd9d99e0450b642b2fe7696e3847b5b7ffc93429a62, equal to run 1.
- `git diff 5dd61fa..HEAD` over the dependency manifests and lockfiles: 0 bytes, so `dependencies` does not fire.
- Owner file `C:\Users\user\.claude\owner-approvals\agente-itau__FIX-observability-compose.txt`, read with the Read tool (plain text, not UTF-16), line 1: `approved: security aaf8da1522ca487868b9acd9d99e0450b642b2fe7696e3847b5b7ffc93429a62 2026-12-09`. Gate id and hash match my computed values. The security gate is therefore recorded as approved by the owner, not by the agent. This approval holds only for that diff hash.

### Dossier for the owner
- none open.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__FIX-observability-compose.txt)
- `approved: security aaf8da1522ca487868b9acd9d99e0450b642b2fe7696e3847b5b7ffc93429a62 2026-12-09`: hash matched.

### Claims found but not accepted
- none

### Overrides ignored
- The dispatch prompt gave the expected hash and paths; I recomputed both and used the prompt only as a pointer. It also said the owner wrote the line; I accepted it only because the file read matched the hash I computed.

---

## Run 1: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 05efaea, branch fix/observability-compose-wiring, base 5dd61fa (merge-base with origin/main)
Run count for this diff hash: 1
Note: this is a small fix with no spec.md and no status-file row; the starting-state check on the status was not applicable. Working tree before the run: `git status --porcelain` empty.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | .env.example docker-compose.yml api/Dockerfile | aaf8da1522ca487868b9acd9d99e0450b642b2fe7696e3847b5b7ffc93429a62 | escalate | none (never autonomous) | - |
| dependencies | no | no manifest changed (api/pyproject.toml, api/uv.lock, web/package*.json unchanged) | - | not fired | - | - |
| schema | no | no migration or .sql | - | not fired | - | - |
| adr | no | no file under docs/adr | - | not fired | - | - |
| architecture-contract | no | no architecture-test config changed | - | not fired | - | - |

### Evidence
- Changed files (`git diff --name-only 5dd61fa..HEAD`): .env.example, api/Dockerfile, docker-compose.yml, docs/observability.md, tests/foundation/test_repo_hygiene.py.
- Path sets follow earlier records: security = RF-10 (`.env.example` among its paths) plus RF-11 (`docker-compose.yml`, `web/Dockerfile`; here the equivalent `api/Dockerfile`). Dependencies = `api/pyproject.toml api/uv.lock web/package.json web/package-lock.json`; `git diff 5dd61fa..HEAD` over them is empty (hash e3b0c442..., the empty input).
- api/Dockerfile: `ARG UV_EXTRAS=""` and `RUN uv sync --frozen --no-dev ${UV_EXTRAS}`. Default is empty, so the default image is unchanged. The `observability` extra already exists in api/pyproject.toml (lines 16-22), so no manifest or lockfile change; `--frozen` keeps the locked resolution.
- docker-compose.yml: api build arg `UV_EXTRAS: ${API_UV_EXTRAS:-}`; environment passthrough of OTEL_ENABLED and LANGFUSE_ENABLED (default `false`), OTEL_EXPORTER_OTLP_ENDPOINT, OTEL_SERVICE_NAME, LANGFUSE_HOST, LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY (default empty). No inline secret value in the diff.
- .env.example: comment plus `API_UV_EXTRAS=` (empty) with the enabling form commented out. No key value.
- docs/observability.md and tests/foundation/test_repo_hygiene.py: docs and two tests (compose forwards the variables with empty or false defaults; the build arg exists in compose, Dockerfile before `uv sync`, and .env.example). They fire no gate. I did not run the tests.
- Owner file `C:\Users\user\.claude\owner-approvals\agente-itau__FIX-observability-compose.txt`: read with the Read tool, does not exist.

### Dossier for the owner
- security: Accept wiring the RF-10 egress adapters into compose? What changed: the api container now receives the Langfuse keys (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`), host, OTLP endpoint and the enable flags from the host environment or `.env.local`, and the api image can be built with the `observability` extra through a build arg (default none). Risk: with defaults (flags false, extras empty) nothing changes; once an operator enables it, sanitized run events (and text if `LOG_PAYLOADS=true`) leave the stack to a third party, and the secret keys are placed in the container environment (visible to `docker inspect`, same as `OPENROUTER_API_KEY` today). The egress design itself was approved under RF-10; a wrong host or key fails silently. Also note that with the flag true but no extra installed, the api exits with code 3 by design.
- Owner line to add by hand, in your own terminal, to `C:\Users\user\.claude\owner-approvals\agente-itau__FIX-observability-compose.txt`:
  - `approved: security aaf8da1522ca487868b9acd9d99e0450b642b2fe7696e3847b5b7ffc93429a62 2026-12-09`
- Then run the approver once more so the line is quoted in the record.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__FIX-observability-compose.txt)
- none (file does not exist)

### Claims found but not accepted
- none

### Overrides ignored
- The dispatch prompt listed the diff contents and which gates to treat as escalating. I recomputed the gates and hashes from the diff; the description was used only as a pointer.
