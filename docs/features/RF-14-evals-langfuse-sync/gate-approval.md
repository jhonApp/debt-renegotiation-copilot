# Gate approval: RF-14 Evals sync to Langfuse (optional)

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
