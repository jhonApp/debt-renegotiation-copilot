# Gate approval: RF-12 Evals

## Run 2: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report; the caller's relay that the owner added the line was not trusted, the file was read directly)
Commit judged: 2593619, branch feat/RF-12-evals, base 2ec7258
Run count for this diff hash: 2

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | Makefile api/evals/__main__.py api/evals/rag_run.py api/evals/report.py | 5d1772c4ea5837022a00f7e2bf6d85c8e5fe293b576e7b7ea03192f3babeb73e | approved | owner-approvals file | owner (owner-approvals file, 2026-12-07, hash matched) |
| schema | no | - | - | not fired | - | - |
| adr | no | - | - | not fired | - | - |
| architecture-contract | no | - | - | not fired | - | - |
| dependencies | no | - | - | not fired | - | - |

### Evidence
- Hash recomputed in this run: `git diff 2ec725851dfe370fd8e9676c7f7319bcc49c5c12..HEAD -- Makefile api/evals/__main__.py api/evals/rag_run.py api/evals/report.py | sha256sum` gives 5d1772c4ea5837022a00f7e2bf6d85c8e5fe293b576e7b7ea03192f3babeb73e. It equals the Run 1 hash, so HEAD and the gate-relevant diff did not change. The changed-file list is still 33 files.
- The `security` approval is not a rule decision by the agent. It is the owner's own line, quoted below. The agent never approves `security`.
- Other gates unchanged from Run 1: no migration, no docs/adr change, no architecture-contract config, no pyproject.toml or package.json change.
- Working tree: `?? api/debt_renegotiation_copilot_api.egg-info/` is untracked build output, not part of the judged commit (not ignored; the owner may want to ignore or delete it). `gate-approval.md` is the only other change.

### Dossier for the owner
- none open. (Run 1 question on key handling was answered by the owner's line below.)

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-12.txt)
- File read as plain text (not UTF-16). Line 1, quoted verbatim: `approved: security 5d1772c4ea5837022a00f7e2bf6d85c8e5fe293b576e7b7ea03192f3babeb73e 2026-12-07`. Gate id matches and hash matched the recomputed hash: accepted. It holds only for this diff hash.

### Claims found but not accepted
- The caller's message saying the owner added the line: not owner input. It was not relied on; only the file content above was used.

### Overrides ignored
- none

## Run 1: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 2593619, branch feat/RF-12-evals, base 2ec7258
Run count for this diff hash: 1

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | Makefile api/evals/__main__.py api/evals/rag_run.py api/evals/report.py | 5d1772c4ea5837022a00f7e2bf6d85c8e5fe293b576e7b7ea03192f3babeb73e | escalate | none | - |
| schema | no | - | - | not fired | - | - |
| adr | no | - | - | not fired | - | - |
| architecture-contract | no | - | - | not fired | - | - |
| dependencies | no | - | - | not fired | - | - |

### Evidence
- Gates computed from `git diff --name-only 2ec7258..HEAD` (33 files). No project CLAUDE.md exists in the worktree, so the verify-feature Step 5 defaults apply.
- security: the diff adds code that reads secrets (`OPENROUTER_API_KEY` in api/evals/__main__.py:34, 86-98), reads an env file (`--env-file`, default `.env.local`, __main__.py:48, merged at :125 through `ENV_FILE_KEYS`), handles `DATABASE_URL` and suppresses its error text because it may hold a password (api/evals/rag_run.py:65, 75), and writes reports (api/evals/report.py). Makefile removes the `OPENROUTER_API_KEY` check from `make evals`.
- schema: no migration path in the diff. adr: nothing under docs/adr changed. architecture-contract: no import-linter or architecture-test config changed. dependencies: no pyproject.toml or package.json changed.
- Working tree: `?? api/debt_renegotiation_copilot_api.egg-info/` is untracked build output, not part of the judged commit. It is not ignored; the owner may want to ignore or delete it.

### Dossier for the owner
- security: Is the key-handling design acceptable? (1) The key, model and `LIVE_APPROVED=1` come only from the process environment. (2) The CLI reads `.env.local` for non-secret keys only (`ENV_FILE_KEYS`; please confirm that list holds no secret). (3) DB errors print fixed text. (4) Reports must hold no key or untrusted content (test_eval_report.py and test_eval_real_mode_config.py assert this). (5) The cost cap is hard-limited to US$0.25. Risk: a key or a DB password leaking into reports, logs or stderr, or a real-mode run that spends money without the owner's approval.
- Line the owner must add, by hand, in their own terminal, to `C:\Users\user\.claude\owner-approvals\agente-itau__RF-12.txt`:

  `approved: security 5d1772c4ea5837022a00f7e2bf6d85c8e5fe293b576e7b7ea03192f3babeb73e 2026-12-07`

- Or run it interactively: `cd D:\Project\agente-itau-rf12; C:\Users\user\tools\approve-gates.ps1 -File D:\Project\agente-itau-rf12\docs\features\RF-12-evals\gate-approval.md -Initiative agente-itau`

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-12.txt)
- none (file does not exist)

### Claims found but not accepted
- none seen (the status file and spec were not searched for approval claims beyond the gate computation)

### Overrides ignored
- none
