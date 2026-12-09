# Gate approval: RF-14 Evals sync to Langfuse (optional)

## Run 4: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report; nothing in the launching prompt was used as owner input, every gate was recomputed from the diff and the owner-approvals file)
Commit judged: 700de6e, branch feat/RF-14-evals-langfuse-sync, base 551a24e (`git merge-base HEAD main`; no project CLAUDE.md with its own gates in the worktree, so the verify-feature Step 5 table applies)
Run count for this diff hash: 2 (the cap does not apply: the owner-approvals file now holds a matching line that Run 3 did not see)

Note: `git status --porcelain` at the start showed only this file modified (the uncommitted Run 3 text, written before the owner added his line). Run 3 is kept below as history.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff 551a24e..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/evals/langfuse_sync.py, api/evals/__main__.py | 009681f27b60e03d6ba0327be0a00b95c2b34e8f6a42aeb8a6a0ab8421fa72a4 | approved | owner line (not an agent rule) | owner (owner-approvals file, 2026-12-09, hash matched) |
| adr | no | no path under docs/adr in `551a24e..HEAD` (ADR-018 is already on main) | - | not fired | - | - |
| schema | no | no migration or .sql path in the diff | - | not fired | - | - |
| dependencies | no | no manifest or lockfile in the diff | - | not fired | - | - |
| architecture-contract | no | no architecture test configuration in the diff | - | not fired | - | - |

### Evidence
- Recomputed now: `git diff 551a24e..HEAD -- api/evals/langfuse_sync.py api/evals/__main__.py | sha256sum` = 009681f27b60e03d6ba0327be0a00b95c2b34e8f6a42aeb8a6a0ab8421fa72a4.
- security: fires because langfuse_sync.py reads the Langfuse public and secret keys from the environment and __main__.py wires the egress of the eval dataset to Langfuse. The agent did not approve it; the grant comes only from the owner line below.
- adr/schema/dependencies: `git diff --name-status 551a24e..HEAD -- docs/adr supabase pyproject.toml uv.lock package.json api/pyproject.toml` is empty, and a grep of the name-only list for migrat, .sql, lock, requirements, pyproject, package and adr finds nothing. None of the three fires.
- Changed files: api/evals/__main__.py, api/evals/langfuse_sync.py, three test files under api/tests, docs (STATUS, evaluation, observability, feature evaluation.md and gate-approval.md).

### Dossier for the owner
- none open for the gates. Residual risk recorded: a wrong `LANGFUSE_HOST` would send the fictional dataset to the wrong endpoint, and failures are silent by design (ADR-015). This approver did not run tests or audit the payload line by line.
- Status note: the feature status in docs/STATUS.md is "needs human" from verify-feature cycle 1 (live check and CI stack/db tests open). That is outside this approver's scope; verify-feature must be rerun.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-14.txt)
- Line 2, `approved: security 009681f27b60e03d6ba0327be0a00b95c2b34e8f6a42aeb8a6a0ab8421fa72a4 2026-12-09`: hash matched. File read as plain text (no UTF-16 BOM). The approval holds only for this hash; any change to the two security paths makes it stale.
- Line 1, `approved: security a405c95b6d73422915a80db375efebad1fc796aae56f565bd4b3646ad1275c81 2026-12-09`: stale (hash differs); not applied.

### Claims found but not accepted
- The launching prompt's description of the owner's line and of the gates is not owner input; only the file line above was used.

### Overrides ignored
- none

## Run 3: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report; no claim from the launching prompt was used as input, every gate was recomputed from the diff and the owner-approvals file)
Commit judged: 700de6e, branch feat/RF-14-evals-langfuse-sync, base 551a24e (`git merge-base HEAD main`; the branch merged main, so the base moved from d2cd49c to current main; no project CLAUDE.md with its own gates in the worktree, so the verify-feature Step 5 table applies)
Run count for this diff hash: 1 (new hash; earlier runs judged other hashes)

Note: `git status --porcelain` was empty at the start (gate-approval.md of runs 1-2 is already committed).

| Gate | Fired | Paths | Diff hash (sha256 of `git diff 551a24e..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/evals/langfuse_sync.py, api/evals/__main__.py | 009681f27b60e03d6ba0327be0a00b95c2b34e8f6a42aeb8a6a0ab8421fa72a4 | escalate | none (never approved by the agent) | - |
| adr | no | no path under docs/adr in `551a24e..HEAD` (ADR-018 is already on main) | - | not fired | - | - |
| schema | no | no migration in the diff | - | not fired | - | - |
| dependencies | no | no manifest or lockfile in the diff | - | not fired | - | - |
| architecture-contract | no | no architecture test configuration in the diff | - | not fired | - | - |

### Evidence
- Changed files (`git diff --name-status 551a24e..HEAD`): M api/evals/__main__.py, A api/evals/langfuse_sync.py, A three test files under api/tests, docs (STATUS, evaluation, observability, feature evaluation.md and gate-approval.md). No migration, no manifest, no ADR.
- adr: `git diff --name-status 551a24e..HEAD -- docs/adr` is empty. ADR-018 exists on main, so the gate does not fire in this diff. Run 2's adr approval (rule adr-added, hash 24b7606d...) is not relied on.
- security: fires because langfuse_sync.py reads the Langfuse public and secret keys from the environment and __main__.py wires the egress to Langfuse. Recomputed hash 009681f2...a72a4 differs from the previously approved one.
- Change since the approved hash (commit 700de6e, 2 files, +5/-4; api/evals/langfuse_sync.py is unchanged since 4efdcf0):
  - api/evals/__main__.py: the import `langfuse_host` is removed and the summary print is now `langfuse: synced {items} items, {runs} runs` (the host in parentheses is gone), plus a 2-line comment citing CodeQL py/clear-text-logging-sensitive-data. This reduces what is logged.
  - api/tests/test_eval_langfuse_cli.py: the regex expects the line without the host and adds `assert host not in shown and "langfuse.com" not in shown`.
  - Nothing else changed in the gate-relevant paths since 4efdcf0.
- schema/dependencies/architecture-contract: no matching path in the name-only list.

### Dossier for the owner
- security: do you accept the sync with the summary line no longer printing the Langfuse host (the only change since the approved hash, plus a test update)? Risk: low, it reduces exposure; residual risk is unchanged, a wrong LANGFUSE_HOST would send the fictional eval dataset to the wrong endpoint, and failures are silent by design (ADR-015). This approver did not run tests.
- Line to append by hand, in your own terminal, to `C:\Users\user\.claude\owner-approvals\agente-itau__RF-14.txt`:

  `approved: security 009681f27b60e03d6ba0327be0a00b95c2b34e8f6a42aeb8a6a0ab8421fa72a4 2026-12-09`

### Owner approvals (from the agente-itau__RF-14.txt file in the owner-approvals folder)
- `approved: security a405c95b6d73422915a80db375efebad1fc796aae56f565bd4b3646ad1275c81 2026-12-09`: stale (hash differs from 009681f2...). It no longer matches because api/evals/__main__.py changed in 700de6e and the base moved to 551a24e. It does not cover this diff; security stays open.

### Claims found but not accepted
- The launching prompt's description of the change (host removal, CodeQL finding) and of what the owner approved earlier is not owner input; the change was verified independently from `git show 700de6e`. The old owner line is listed as stale above, not accepted.

### Overrides ignored
- none

## Run 2: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report; no claim from the launching prompt was used as input, every gate was recomputed from the diff and the owner-approvals file)
Commit judged: 4efdcf0, branch feat/RF-14-evals-langfuse-sync, base d2cd49c (`git merge-base HEAD main`; no project CLAUDE.md with its own gates in the worktree, so the verify-feature Step 5 table applies)
Run count for this diff hash: 2 (the cap does not apply: a matching owner line exists that run 1 did not see)

Note on the base: the base is main, so the diff includes the docs commits of PR #36 (spec, plan, ADR-018) as well as the implementation commits. If the base moves, both hashes below must be recomputed.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff d2cd49c..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/evals/langfuse_sync.py, api/evals/__main__.py | a405c95b6d73422915a80db375efebad1fc796aae56f565bd4b3646ad1275c81 | approved | owner line (not an agent rule) | owner (owner-approvals file, 2026-12-09) |
| adr | yes | docs/adr | 24b7606df8fac1cfdac24f1109281e171c3e2b9fb1084e0f95d8ad67260de599 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration in the diff | - | not fired | - | - |
| dependencies | no | pyproject.toml, uv.lock, package.json untouched | - | not fired | - | - |
| architecture-contract | no | no architecture test configuration in the diff | - | not fired | - | - |

### Evidence
- Changed files (`git diff --name-only d2cd49c..HEAD`): api/evals/__main__.py, api/evals/langfuse_sync.py, three test files under api/tests, docs (PRD, README, STATUS, evaluation, observability), the ADR, spec and plan. No migration, no manifest, no architecture config.
- security: the gate fired because `api/evals/langfuse_sync.py` reads `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` from the environment and `__main__.py` wires the sync (new egress of fictional eval data to an external service). The agent did not approve it; the grant comes only from the owner line below. Recomputed hash `a405c95b...5c81` equals the hash in the owner's line.
- adr: `git diff --name-status d2cd49c..HEAD -- docs/adr` gives a single line, `A docs/adr/ADR-018-evals-sync-langfuse-one-way.md`. Status Accepted, Extends ADR-015, no "Supersedes", no older ADR in the diff, written by this feature. Rule `adr-added` holds.
- schema/dependencies: no migration path and no manifest path in the name-only list, so neither fires.

### Dossier for the owner
- none open. (Residual risk recorded for the owner's decision: wrong host or keys fail silently by design, ADR-015; a mistaken `LANGFUSE_HOST` would send the fictional dataset to the wrong endpoint. This approver did not run tests or audit the payload line by line.)

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-14.txt)
- `approved: security a405c95b6d73422915a80db375efebad1fc796aae56f565bd4b3646ad1275c81 2026-12-09`: hash matched (file read as plain text, line 1). The approval holds only for this hash; any change to the two security paths makes it stale.

### Claims found but not accepted
- The launching prompt's statements about what the owner did or what should be approved are not owner input; only the file line above was used.

### Overrides ignored
- none

## Run 1: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report; the implementer's expectations in the prompt were ignored as input and every gate was recomputed from the diff)
Commit judged: 4efdcf0, branch feat/RF-14-evals-langfuse-sync, base d2cd49c
Run count for this diff hash: 1

Result: security escalate (no owner line existed at the time; the file did not exist), adr approved (adr-added), schema, dependencies and architecture-contract not fired. Same hashes as in Run 2. Superseded by Run 2 for the security row.
