# Gate approval: RF-09 API + workflow

## Run 2: 2026-12-08
Approver: gate-approver (separate session; did not read the implementer's report; the caller's relay of the owner's approval was not trusted, only the file was read)
Commit judged: acb2f16, branch feat/RF-09-api-workflow, base 2ec7258 (HEAD unchanged since run 1)
Run count for this diff hash: 2 (cap reached; a third agent run on this hash is refused)

Working tree: untracked build output `api/debt_renegotiation_copilot_api.egg-info/` and this file only.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/app/http/{__init__,app,auth,debug,deps,errors,health,links,routes}.py, api/app/config.py, api/app/errors.py, .env.example, docker-compose.yml | 610170f05e7310127ed71c8c60c0dd7b46cbf3b37f5b0c89d0a24e1363b5f130 | approved by the owner | none (owner input) | owner (owner-approvals file, 2026-12-08, hash matched) |
| dependencies | yes | api/pyproject.toml, api/uv.lock | 2859ecaa0147522b2357fe68fc15b8afca22f3dd74181bf7fdd7a8fb592da1dd | approved by the owner | none (owner input) | owner (owner-approvals file, 2026-12-08, hash matched) |
| schema | no | no migration in the diff | - | not fired | - | - |
| adr | no | no ADR file in the diff | - | not fired | - | - |
| architecture-contract | no | no architecture test config in the diff | - | not fired | - | - |

### Evidence
- Hashes recomputed in this run with `git diff 2ec7258..HEAD -- <paths> | sha256sum`: security 610170f0...f130 and dependencies 2859ecaa...a1dd, both identical to run 1 (same HEAD, same paths).
- The security paths were also recomputed as directories (`api/app/http`, `api/app/config.py`, `api/app/errors.py`, `.env.example`, `docker-compose.yml`) and give the same security hash.
- The gate-approver does not approve `security`. It is recorded as approved only because the owner's own file holds the matching line.

### Dossier for the owner
- none open. The run 1 dossier questions (link check order, 401 vs 403, debug filtering, CORS, privacy, langsmith inertness) were covered by the owner's approval lines; this approver did not re-judge them.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-09.txt)
File read with the Read tool. Encoding: UTF-8 with a byte-order mark (bytes EF BB BF at the start of line 1), no NUL bytes, so it is not UTF-16. The BOM is an encoding prefix only; the text after it is read as written. Nothing was rewritten.
- `approved: security 610170f05e7310127ed71c8c60c0dd7b46cbf3b37f5b0c89d0a24e1363b5f130 2026-12-08`: gate id and hash matched. Accepted.
- `approved: dependencies 2859ecaa0147522b2357fe68fc15b8afca22f3dd74181bf7fdd7a8fb592da1dd 2026-12-08`: gate id and hash matched. Accepted.
Both lines hold only for these hashes. Any new commit touching these paths makes them stale.

### Claims found but not accepted
- The caller's prompt says the owner approved both gates by hand. Not used as evidence; the file lines above are the only basis.
- docs/STATUS.md:16 gate column `pending` is not an approval (from run 1).

### Overrides ignored
- none

## Run 1: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report; the implementer's opinions in the prompt, if any, were ignored)
Commit judged: acb2f16, branch feat/RF-09-api-workflow, base 2ec7258
Run count for this diff hash: 1

Status file row (docs/STATUS.md:16): `implemented`. Working tree: only the untracked build output `api/debt_renegotiation_copilot_api.egg-info/` (ignored by instruction, not part of the diff).
Project CLAUDE.md: none found in the worktree or the main checkout, so the default gate table of verify-feature Step 5 applies.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/app/http/{__init__,app,auth,debug,deps,errors,health,links,routes}.py, api/app/config.py, api/app/errors.py, .env.example, docker-compose.yml | 610170f05e7310127ed71c8c60c0dd7b46cbf3b37f5b0c89d0a24e1363b5f130 | escalate | none | - |
| dependencies | yes | api/pyproject.toml, api/uv.lock | 2859ecaa0147522b2357fe68fc15b8afca22f3dd74181bf7fdd7a8fb592da1dd | escalate | none | - |
| schema | no | no migration in the diff | - | not fired | - | - |
| adr | no | no ADR file in the diff | - | not fired | - | - |
| architecture-contract | no | no architecture test config in the diff | - | not fired | - | - |

### Evidence
- security: `git diff --name-only 2ec7258..HEAD` lists the new authentication/authorization code. `api/app/http/auth.py` (`require_manager`, `authorize`) and `api/app/http/links.py` (`SELECT 1 FROM manager_customer_links`) implement the 401 and 403 checks. `api/app/http/debug.py` filters runs by manager. `api/app/http/app.py` (`_LazyCors`) and `api/app/config.py` (`_origins`) implement CORS. No autonomy rule names `security`.
- dependencies: `api/pyproject.toml` adds `"langgraph>=1.0"`. `api/uv.lock` adds 690 lines, and the new transitive packages include langchain-core, langchain-protocol, langgraph-checkpoint, langgraph-prebuilt, langgraph-sdk, langsmith, orjson, ormsgpack, requests-toolbelt, tenacity, uuid-utils, websockets, xxhash, zstandard, jsonpatch, jsonpointer, distro and sniffio. The spec (spec.md:113, :140) declares this dependency as intended, but the rubric has no autonomy rule for `dependencies`, and a spec declaration is not an approval.
- schema, adr, architecture-contract: no matching paths in `git diff --name-only 2ec7258..HEAD`.

### Dossier for the owner
- security: Is the access boundary acceptable as implemented? Points to review:
  1. Link check before retrieval: `authorize()` runs `PostgresLinkChecker.is_linked` before the graph. Confirm no session load, MCP call, RAG search or LLM call happens earlier (spec ADR-008, T3). Tests: api/tests/http/test_auth.py.
  2. 401 vs 403: a missing, blank or malformed `X-Manager-Id` gives UNAUTHENTICATED (401). A missing link and an unknown customer give the same NOT_AUTHORIZED (403), so existence is not leaked. The header is a simulated identity (ADR-008).
  3. Debug filtering: `/debug/runs/{id}` and `/debug/runs` show a run only to the manager on its events. Unknown and foreign runs both return 404. `/debug/metrics` needs a manager header but is aggregate and not filtered. Routes are on by default (`DEBUG_ROUTES_ENABLED=true`) in .env.example and docker-compose.yml.
  4. CORS: one origin by default (`http://localhost:<WEB_PORT>`). `*` and origins with a path are rejected in config. Methods are GET, POST and OPTIONS, credentials are off, and the allowed headers are Content-Type, X-Manager-Id and X-Trace-Id.
  5. Privacy: confirm no message text reaches events, error bodies or logs (api/tests/http/test_privacy.py).
  Risk: with simulated auth, any caller who knows a linked manager id can act as that manager. This is accepted by ADR-008 only for the demo.
- dependencies: Accept `langgraph>=1.0` and its transitive tree (about 18 new packages, including langsmith and websockets) in `api/pyproject.toml` and `api/uv.lock`? Risk: a supply-chain surface larger than the feature needs. langsmith is an outbound tracing client, so confirm it is inactive without a LangSmith key or tracing env var.

Lines proposed to the owner in run 1 (the owner has since added them; see run 2):
```
approved: security 610170f05e7310127ed71c8c60c0dd7b46cbf3b37f5b0c89d0a24e1363b5f130 2026-12-07
approved: dependencies 2859ecaa0147522b2357fe68fc15b8afca22f3dd74181bf7fdd7a8fb592da1dd 2026-12-07
```

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-09.txt)
- none: the file did not exist at the time of run 1.

### Claims found but not accepted
- none found in the files read. Docs/STATUS.md:16 shows the gate column as `pending`, which is not an approval.

### Overrides ignored
- none
