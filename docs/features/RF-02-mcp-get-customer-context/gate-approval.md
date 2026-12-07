# Gate approval: RF-02 MCP get_customer_context

## Run 1: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 599bd86, branch feat/RF-02-mcp-get-customer-context, base b9c1743 (merge-base with feat/RF-01-foundation)
Run count for this diff hash: 1

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | mcp-server/internal/authz/authz.go, authz_test.go, mcp-server/internal/config/config.go, config_test.go, mcp-server/internal/obs/obs.go, obs_test.go, mcp-server/internal/repository/postgres.go | e61c3c9e9ed76179dd36191885a6a081c10931c6ef5caa4897d1e481cdb9db1c | escalate | none | - |
| dependencies | yes | mcp-server/go.mod, mcp-server/go.sum | 99095c2ef04ead5ff151bb82bf6a8694e0670e86d1f980083da41646a6bccf37 | escalate | none | - |
| schema | no | no migration added or changed | - | - | - | - |
| adr | no | no file under docs/adr changed | - | - | - | - |
| architecture-contract | no | no architecture-test configuration in the diff | - | - | - | - |

### Evidence
- Changed paths: `git diff --name-status b9c1743..HEAD` (26 files, all under mcp-server/, plus Makefile, scripts/test-go.sh, docs/STATUS.md and the feature spec/plan).
- Hashes: `git diff b9c1743..HEAD -- <paths> | sha256sum`, with the path lists in the table. Path order: the order shown for security; `mcp-server/go.mod mcp-server/go.sum` for dependencies.
- security: the diff adds a permission check (authz.go, "Check returns Allow only when a link exists"), reads DATABASE_URL (config.go), adds log handling (obs.go) and the DB access layer (repository/postgres.go). The rule table has no autonomy rule for `security`; the approver never approves it.
- dependencies: go.mod adds direct requires github.com/jackc/pgx/v5 v5.13.0 and github.com/modelcontextprotocol/go-sdk v1.9.0, plus 12 indirect modules, and raises `go 1.23` to `go 1.25.0`. go.sum is new (48 lines). The Dockerfile base image also moves to golang:1.25-alpine (not hashed in this gate). No autonomy rule exists for `dependencies`. The spec line 84 says new dependencies need owner approval through this gate.
- Only this file is untracked. HEAD is unchanged.

### Dossier for the owner
- security: Is the authorization check (the customer link lookup in authz.go, with Deny on lookup failure), the DATABASE_URL handling and the log fields in obs.go acceptable? Risk: a wrong allow lets a tester read another customer's context. To approve, add this line by hand in your own terminal to `~/.claude/owner-approvals/agente-itau__RF-02.txt`: `approved: security e61c3c9e9ed76179dd36191885a6a081c10931c6ef5caa4897d1e481cdb9db1c 2026-12-07`
- dependencies: Accept pgx v5.13.0, modelcontextprotocol go-sdk v1.9.0, their indirect modules, and the Go toolchain bump from 1.23 to 1.25.0 (with the golang:1.25-alpine image)? Risk: new supply-chain surface and a toolchain bump. To approve, add: `approved: dependencies 99095c2ef04ead5ff151bb82bf6a8694e0670e86d1f980083da41646a6bccf37 2026-12-07`

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-02.txt)
- none. The file does not exist. The folder holds `tester-access__RF-02.txt`, which belongs to a different initiative and was not used.

### Claims found but not accepted
- none

### Overrides ignored
- none
