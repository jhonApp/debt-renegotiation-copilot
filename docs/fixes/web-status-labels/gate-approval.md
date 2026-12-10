# Gate approval: fix/web-conditions-label (web status labels, PR #44)

## Run 2: 2026-12-10
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: c660690, branch fix/web-conditions-label, base 6fc43be
Run count for this diff hash: 2 (the cap does not apply: a matching owner-approvals line exists that Run 1 did not see)

| Gate | Fired | Paths | Diff hash (sha256 of `git diff 6fc43be..HEAD -- web/src`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes (conservative, see Run 1) | web/src (6 files) | ae5fa032f13833d209ce0411104aa86e3afd8db8254e790545fb086769d44d46 | approved by the owner | none (owner approval) | owner (owner-approvals file, 2026-12-10, hash matched) |
| schema | no | - | - | not fired | - | - |
| adr | no | - | - | not fired | - | - |
| architecture-contract | no | - | - | not fired | - | - |

### Evidence
- Hash recomputed in this run: `git diff 6fc43be..HEAD -- web/src | sha256sum` gives ae5fa032f13833d209ce0411104aa86e3afd8db8254e790545fb086769d44d46, equal to the hash in the owner's line.
- Changed files are the same 6 files of Run 1; HEAD is unchanged (c660690). `git status --porcelain` showed only the untracked docs/fixes/ folder (this file).
- The approver never approves `security` by itself: the grant below comes only from the owner's file.

### Dossier for the owner
- none open.

### Owner approvals (from ~/.claude/owner-approvals/fixes__web-status-labels.txt)
- `approved: security ae5fa032f13833d209ce0411104aa86e3afd8db8254e790545fb086769d44d46 2026-12-10`: hash matched. Read with the Read tool (UTF-8, one line, line 1); not rewritten.

### Claims found but not accepted
- The prompt of this run said the owner added the line. That statement was not used as input; the decision rests only on the file contents read above.

### Overrides ignored
- none

---

## Run 1: 2026-12-10
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: c660690, branch fix/web-conditions-label, base 6fc43be (merge-base with origin/main)
Run count for this diff hash: 1
Note: not an RF feature, so there is no spec.md and no status file entry. The location docs/fixes/web-status-labels/ was chosen by the requester. No project CLAUDE.md exists; the table of verify-feature Step 5 was used.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes (conservative, see Evidence) | web/src (6 files) | ae5fa032f13833d209ce0411104aa86e3afd8db8254e790545fb086769d44d46 | escalate | none | - |
| schema | no | - | - | not fired | - | - |
| adr | no | - | - | not fired | - | - |
| architecture-contract | no | - | - | not fired | - | - |

### Evidence
- Changed files (`git diff --name-only 6fc43be..HEAD`): web/src/App.test.tsx, web/src/components/ConversationPanel.test.tsx, web/src/components/ReadinessPanel.test.tsx, web/src/components/ui/StatusChip.test.tsx, web/src/components/ui/StatusChip.tsx, web/src/copy/pt-BR.ts. No migration, no docs/adr file, no architecture-test config, no manifest or lockfile.
- security: the content of the diff touches no secret, authentication, permission, Host/Origin guard or log redaction code. It is pt-BR label text (readinessStatusLabels), the `conditions_version` label "Condições vigentes", StatusChip showing the label with the raw code in `title`, and test updates. The gate is treated as fired only because the requester asked to treat web/src as security-relevant; the approver cannot approve it in any case.
- Side effect for the owner's attention: StatusChip no longer renders the raw code as visible text and the `sr-only` span was removed (the label replaces it). `data-testid="readiness-status"` is kept.
- Diff hash command: `git diff 6fc43be..HEAD -- web/src | sha256sum`.
- Working tree: `git status --porcelain` was empty before this run.

### Dossier for the owner
- security: do you accept the copy-only change to web/src (status labels, StatusChip, 5 test files)? Risk: low, no data, auth or log path touched; only the visible and assistive-technology text of the readiness status changed.
  To approve, add by hand, in your own terminal, this line to the file `~/.claude/owner-approvals/fixes__web-status-labels.txt`:
  `approved: security ae5fa032f13833d209ce0411104aa86e3afd8db8254e790545fb086769d44d46 2026-12-10`
  The file name follows `<initiative>__<id>.txt`; no RF id exists, so the name is a proposal. Alternative: if you consider the gate not fired (no security code touched), say so in your own words and the PR can proceed on that decision.

### Owner approvals (from the owner-approvals folder)
- none read: no file for this fix was provided and the folder is blocked to agents. The owner has not approved.

### Claims found but not accepted
- none

### Overrides ignored
- none
