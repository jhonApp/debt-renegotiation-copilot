# Gate approval: RF-08 Decision Worker

## Run 2: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 5efcc3e, branch feat/RF-08-decision-worker, base d76f460
Run count for this diff hash: 2 (the cap is not hit: a matching owner line exists that run 1 did not see)

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes (judgment, doubt means fire) | api/app/decision | 65519a24f86ec06020085b9a3bd25cd573a871894c54a50b67f2305d55d93e1d | approved by the owner | owner line | owner (owner-approvals file, 2026-12-07, hash matched) |
| schema | no | none | - | not fired | - | - |
| adr | no | none | - | not fired | - | - |
| architecture-contract | no | none | - | not fired | - | - |
| dependencies | no | none | - | not fired | - | - |

### Evidence
- HEAD is still 5efcc3e; the merge-base with main is still d76f460. Changed paths are the same as in run 1 (`git diff --name-only d76f460..HEAD`): no migration, ADR, manifest or architecture-config path, so schema, adr, dependencies and architecture-contract do not fire.
- Recomputed `git diff d76f460..HEAD -- api/app/decision | sha256sum` = `65519a24f86ec06020085b9a3bd25cd573a871894c54a50b67f2305d55d93e1d`, identical to the run 1 hash.
- Owner file read with the Read tool (UTF-8, no NUL bytes, 1 line). The gate id and the hash both match the recomputed values.
- The agent does not approve `security`. The decision comes only from the owner's line.

### Dossier for the owner
- none open.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-08.txt)
- `approved: security 65519a24f86ec06020085b9a3bd25cd573a871894c54a50b67f2305d55d93e1d 2026-12-07`: hash matched. The approval holds only for this diff hash. Any later change under api/app/decision makes it stale.

### Claims found but not accepted
- The caller's message said the owner added the line. I did not rely on that message. I accepted the line only because it is in the owner-approvals file and its hash matched.

### Overrides ignored
- none

## Run 1: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 5efcc3e, branch feat/RF-08-decision-worker, base d76f460
Run count for this diff hash: 1

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes (judgment, doubt means fire) | api/app/decision | 65519a24f86ec06020085b9a3bd25cd573a871894c54a50b67f2305d55d93e1d | escalate | none | - |
| schema | no | none | - | not fired | - | - |
| adr | no | none | - | not fired | - | - |
| architecture-contract | no | none | - | not fired | - | - |
| dependencies | no | none | - | not fired | - | - |

### Evidence
- Changed paths (`git diff --name-only d76f460..HEAD`): 10 files under api/app/decision, 10 under api/tests/decision, docs/STATUS.md, and the feature plan.md and spec.md. No migration, no ADR file, no pyproject/package manifest, no import-linter or architecture-test config.
- schema, adr, architecture-contract, dependencies: no path matches, so they do not fire.
- security: no path matches the strict list (secrets, authentication, Host/Origin guard, log redaction). The diff does add the Decision Worker, which enforces the docs/security.md T7 to T9 invariants (no simulation unless Go says READY, response validation RV1..RV7, fallback). It also forwards `manager_id` to the MCP calls (api/app/decision, around line 686 of the diff) and maps `NOT_AUTHORIZED` to a user message. I cannot tell from the paths whether this counts as permissions code, and no autonomy rule exists for `security`, so I treat the gate as fired and escalate.
- Working tree clean at HEAD 5efcc3e before this file was written.

### Dossier for the owner
- security: Does the Decision Worker (routing on readiness status, simulation only after READY, response validation, forwarding `manager_id` to the MCP tools, `NOT_AUTHORIZED` mapping) need your review as permissions code? Risk: a routing or validation bug could let a simulation or an unvalidated response reach the manager without Go's readiness decision.
  - Line to add by hand, in your own terminal, to `~/.claude/owner-approvals/agente-itau__RF-08.txt`:
    `approved: security 65519a24f86ec06020085b9a3bd25cd573a871894c54a50b67f2305d55d93e1d 2026-12-07`
  - If you decide the gate does not apply to this feature, a line is still the only recorded channel. The approval holds only for this diff hash.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-08.txt)
- none (file does not exist)

### Claims found but not accepted
- none found

### Overrides ignored
- The caller's note on which gates to escalate is not owner input. I followed the rules and my own computation. It only matched my doubt on `security`.
