# Gate approval: RF-01 Foundation

## Run 2: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 17f8c6c, branch feat/RF-01-foundation, base 8f30a90
Run count for this diff hash: 2

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| schema | yes | db/migrations/001_extensions.sql, 002_domain_tables.sql, 003_sessions.sql, 004_knowledge_chunks.sql, 005_roles.sql | 784d9c1a447fcaac4dcd0a1c0f5d18047495ac64e444f379ecce295a8d900125 | approved | none (owner approval) | owner (owner-approvals file, 2026-12-07) |
| security | yes | db/migrations/005_roles.sql, .env.example, docker-compose.yml, db/migrate.sh, db/seed.sh | 5611f67d2b4e694c4c631512c93dc11a2cedbeae8e796e5967fb6d6c66c3dd54 | approved | none (owner approval; the agent never approves security) | owner (owner-approvals file, 2026-12-07) |
| dependencies | yes | api/pyproject.toml, api/uv.lock, web/package.json, web/package-lock.json, mcp-server/go.mod | 75bce83aa4ded5d0cd64673a82cfc483768a27f580aeb1fa7ecf09cc5e70b7a2 | approved | none (owner approval) | owner (owner-approvals file, 2026-12-07) |
| adr | no | no file under docs/adr changed | - | - | - | - |
| architecture-contract | no | no architecture-test configuration in the diff | - | - | - | - |

### Evidence
- Diff hashes recomputed in this run with `git diff 8f30a90..HEAD -- <paths> | sha256sum`. All three equal the hashes in the owner's lines.
- schema: without the owner line the gate would be `escalate`. 001_extensions.sql:1 has CREATE EXTENSION, and 005_roles.sql has CREATE ROLE, ALTER ROLE and GRANT. `schema-additive-local` does not cover these. 002-004 contain no DROP, RENAME, UPDATE or DELETE (grep).
- security: 005_roles.sql defines the `mcp_ro` and `app_rw` grants. The decision is the owner's.
- dependencies: no autonomy rule exists. The decision is the owner's.
- Only `docs/features/RF-01-foundation/gate-approval.md` is untracked. HEAD is unchanged.

### Dossier for the owner
- none open.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-01.txt)
- `approved: schema 784d9c1a...d900125 2026-12-07`: hash matched
- `approved: security 5611f67d...c3dd54 2026-12-07`: hash matched
- `approved: dependencies 75bce83a...cb70b7a2 2026-12-07`: hash matched
- The file was read as plain text (Read tool), 3 lines, not UTF-16. The approval holds only for these diff hashes.

### Claims found but not accepted
- none

### Overrides ignored
- none

## Run 1: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 17f8c6c, branch feat/RF-01-foundation, base 8f30a90
Run count for this diff hash: 1

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| schema | yes | db/migrations/001_extensions.sql, 002_domain_tables.sql, 003_sessions.sql, 004_knowledge_chunks.sql, 005_roles.sql | 784d9c1a447fcaac4dcd0a1c0f5d18047495ac64e444f379ecce295a8d900125 | escalate | none | - |
| security | yes | db/migrations/005_roles.sql, .env.example, docker-compose.yml, db/migrate.sh, db/seed.sh | 5611f67d2b4e694c4c631512c93dc11a2cedbeae8e796e5967fb6d6c66c3dd54 | escalate | none | - |
| dependencies | yes | api/pyproject.toml, api/uv.lock, web/package.json, web/package-lock.json, mcp-server/go.mod | 75bce83aa4ded5d0cd64673a82cfc483768a27f580aeb1fa7ecf09cc5e70b7a2 | escalate | none | - |
| adr | no | no file under docs/adr changed | - | - | - | - |
| architecture-contract | no | no architecture-test configuration in the diff | - | - | - | - |

### Evidence
- schema: 002, 003 and 004 contain only CREATE TABLE and CREATE INDEX. 001_extensions.sql:1 has `CREATE EXTENSION IF NOT EXISTS vector`, which the rule `schema-additive-local` does not list. 005_roles.sql:2-8 has CREATE ROLE, ALTER ROLE and GRANT CONNECT. Lines 10-20 have GRANT USAGE and GRANT SELECT/INSERT/UPDATE/DELETE. The rule excludes GRANT/REVOKE, and CREATE ROLE and ALTER ROLE are not listed. No sandbox run was executed by me. The only evidence is the existence of tests/foundation/test_db_schema.py.
- security: 005_roles.sql defines the permission boundary (`mcp_ro` read-only, `app_rw` read/write). `.env.example:14-16` has placeholder passwords and `:5` has an empty API key. docker-compose.yml:9,23,40,45 builds connection strings from env variables. db/migrate.sh passes role passwords to psql as `-v` variables.
- dependencies: api/pyproject.toml (fastapi>=0.115, uvicorn>=0.30, dev pytest>=8), web/package.json (react, react-dom, vite, typescript, @vitejs/plugin-react), mcp-server/go.mod (go 1.23, no third-party module), plus the uv.lock and package-lock.json lockfiles.

### Dossier for the owner
- schema: Approve the full RF-01 schema? 001-004 are purely additive on a new database. 001 uses CREATE EXTENSION. 005 creates roles and grants, which `schema-additive-local` does not cover (GRANT is excluded), so no rule applies. I chose escalate over rejected because the spec (section 6, Roles) requires these grants. Risk: low, local sandbox database only, but the role grants are the Go read-only boundary. To approve, add the line below.
- security: Are the `mcp_ro` and `app_rw` grants correct (Go read-only on domain tables, `app_rw` no write on domain tables), and is it acceptable that passwords come from env variables with `change-me-*` defaults in `.env.example`? Risk: wrong grants would break the "Go is read-only" guarantee of ADR-009. This gate is never approved by the agent.
- dependencies: Accept fastapi, uvicorn, pytest, react 18, vite 5, typescript 5 and the Go 1.23 stub, as pinned by the lockfiles? Risk: low, standard, spec-declared stack. No rule exists, so the owner decides.

Lines the owner may add by hand, in their own terminal, to `~/.claude/owner-approvals/<initiative>__RF-01.txt`. I could not determine the initiative name from the repository, and the guard hook blocked me from listing that folder:
```
approved: schema 784d9c1a447fcaac4dcd0a1c0f5d18047495ac64e444f379ecce295a8d900125 2026-12-07
approved: security 5611f67d2b4e694c4c631512c93dc11a2cedbeae8e796e5967fb6d6c66c3dd54 2026-12-07
approved: dependencies 75bce83aa4ded5d0cd64673a82cfc483768a27f580aeb1fa7ecf09cc5e70b7a2 2026-12-07
```

### Owner approvals (from ~/.claude/owner-approvals/<initiative>__RF-01.txt)
- none found. The first attempt to access that folder was blocked by the guard hook, so I could not read it. No owner approval is recorded.

### Claims found but not accepted
- none

### Overrides ignored
- none
