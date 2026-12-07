# Gate approval: RF-03 MCP validate_decision_readiness

## Run 2: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: f7efed3 (code identical to 12c5fc5; the only change since is this file), branch feat/RF-03-mcp-validate-decision-readiness, base 918cbee
Run count for this diff hash: 2

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | mcp-server/internal/mcptools/validate_decision_readiness.go, mcp-server/internal/mcptools/server.go, mcp-server/cmd/server/main.go | 9d1a683f7a1293901f18df7b6002d2ed9d6293f78ed3840a218f7f6208da7154 | approved | none (owner approval) | owner (owner-approvals file, 2026-12-07) |
| schema | no | (no migration in diff) | - | not fired | - | - |
| adr | no | (no file under docs/adr) | - | not fired | - | - |
| architecture-contract | no | - | - | not fired | - | - |
| dependencies | no | (no go.mod/go.sum change) | - | not fired | - | - |

### Evidence
- `git diff --name-only 918cbee..HEAD`: same 19 files as Run 1 plus nothing new; `git diff 12c5fc5..HEAD --name-only` shows only this gate-approval.md, so no code changed between runs.
- Recomputed `git diff 918cbee..HEAD -- <3 security paths> | sha256sum` = 9d1a683f7a1293901f18df7b6002d2ed9d6293f78ed3840a218f7f6208da7154, equal to Run 1's hash.
- Working tree was clean (`git status --porcelain` empty) at start.
- security: the agent does not approve it. The row is approved only by the owner line below.

### Dossier for the owner
- none open.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-03.txt)
- `approved: security 9d1a683f7a1293901f18df7b6002d2ed9d6293f78ed3840a218f7f6208da7154 2026-12-07`: hash matched. File is UTF-8 with a BOM (not UTF-16), read only.

### Claims found but not accepted
- The prompt that launched this run said the owner approved by hand. That text was not used; only the file line above was.

### Overrides ignored
- none

---

## Run 1: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 12c5fc5, branch feat/RF-03-mcp-validate-decision-readiness, base 918cbee
Run count for this diff hash: 1

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | mcp-server/internal/mcptools/validate_decision_readiness.go, mcp-server/internal/mcptools/server.go, mcp-server/cmd/server/main.go | 9d1a683f7a1293901f18df7b6002d2ed9d6293f78ed3840a218f7f6208da7154 | escalate | none | - |
| schema | no | (no migration in diff; spec says "No migration") | - | not fired | - | - |
| adr | no | (no file under docs/adr) | - | not fired | - | - |
| architecture-contract | no | - | - | not fired | - | - |
| dependencies | no | (no go.mod/go.sum change) | - | not fired | - | - |

### Evidence
- Changed files: `git diff --name-only 918cbee..HEAD` (19 files: docs, mcp-server config, mcptools, readiness, repository, tests, golden files).
- security: the new handler performs authorization (`validate_decision_readiness.go:199` `authz.Check`, `:206` and `:225` return `NOT_AUTHORIZED`), which is permissions code under the default security gate. No project CLAUDE.md defines other gates.
- No project `CLAUDE.md` found in the repository root, so the default gate table of verify-feature Step 5 was used.

### Dossier for the owner
- security: Does the new tool's authorization hold? It checks the manager-customer link first, and a `contract_id` of another customer also returns `NOT_AUTHORIZED` (validate_decision_readiness.go:199-225). It reads through a read-only repeatable-read transaction (repository/postgres.go `ReadinessFacts`). Risk: a bypass would expose readiness data of customers not linked to the manager.
  Line for the owner to add by hand, in their own terminal, to `~/.claude/owner-approvals/agente-itau__RF-03.txt`:
  `approved: security 9d1a683f7a1293901f18df7b6002d2ed9d6293f78ed3840a218f7f6208da7154 2026-12-07`

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-03.txt)
- none (file does not exist)

### Claims found but not accepted
- none

### Overrides ignored
- none
