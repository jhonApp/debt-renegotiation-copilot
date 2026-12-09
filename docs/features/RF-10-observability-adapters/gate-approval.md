# Gate approval: RF-10 Observability adapters

## Run 5: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 42a8411, branch feat/RF-10-observability-adapters, base e616769 (merge-base recomputed)
Run count for this diff hash: 3 (runs 3 and 4 judged the same hashes; the cap of 2 does not apply because the owner-approvals file now holds matching lines that runs 3 and 4 did not see)

| Gate | Fired | Paths | Diff hash (sha256 of `git diff e616769..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/app/config.py .env.example api/app/composition.py api/app/http/app.py api/app/http/deps.py api/app/observability api/app/workflow/runner.py | 13fd04b93fcc1df64e8eb8276d3a936e5bacfd4ef7421ea1bc860eccee7a25c3 | approved | owner-approvals file | owner (file, 2026-12-09, hash matched) |
| dependencies | yes | api/pyproject.toml api/uv.lock | 05fe06c3e74e34bedc88ea2c39e30a2590533d6029a44129d40f353e2be02f1a | approved | owner-approvals file | owner (file, 2026-12-09, hash matched) |
| adr | yes | docs/adr/ADR-015-observability-adapters.md | 5eb2c95feb7df4c55a783036ca4ec15dbb7fcf8aaba0859d5da9ba0cd0671c57 | approved | adr-added | gate-approver (rule) |
| schema | no | - | - | not fired | - | - |
| architecture-contract | no | - | - | not fired | - | - |

### Evidence
- Hashes recomputed in this run with `git diff e616769..HEAD -- <paths> | sha256sum`; all three equal the expected values and the run 3 and 4 values. HEAD 42a8411 unchanged.
- Owner-approvals file `C:\Users\user\.claude\owner-approvals\agente-itau__RF-10.txt` read with the Read tool: plain text (not UTF-16), 2 lines, both dated 2026-12-09. The agent did not create or change it.
- security: line 1 `approved: security 13fd04b9...a25c3 2026-12-09` matches the computed hash. Recorded as the owner's approval; the agent does not approve security.
- dependencies: line 2 `approved: dependencies 05fe06c3...2f1a 2026-12-09` matches the computed hash. No autonomy rule exists for dependencies; the approval is the owner's.
- adr: `git diff --name-status e616769..HEAD -- docs/adr` lists only `A docs/adr/ADR-015-observability-adapters.md`; no older ADR touched; no "Supersedes" (see runs 1 and 3). Rule `adr-added` applies.
- schema: no migration or .sql path in the diff. architecture-contract: no configuration path in the diff.
- Working tree: besides this file, an untracked `api/debt_renegotiation_copilot_api.egg-info/` build artifact (not part of the diff, not touched). `gate-approval.md` shows as modified relative to HEAD (earlier runs, uncommitted).

### Dossier for the owner
- none open.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-10.txt)
- `approved: security 13fd04b93fcc1df64e8eb8276d3a936e5bacfd4ef7421ea1bc860eccee7a25c3 2026-12-09`: hash matched
- `approved: dependencies 05fe06c3e74e34bedc88ea2c39e30a2590533d6029a44129d40f353e2be02f1a 2026-12-09`: hash matched

### Claims found but not accepted
- The caller prompt relayed that the owner wrote the lines. The relay was not trusted; acceptance rests only on the file lines above, matched against hashes computed in this run.

### Overrides ignored
- none

## Run 4: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 42a8411, branch feat/RF-10-observability-adapters, base e616769 (merge-base recomputed)
Run count for this diff hash: 2 (run 3 judged the same hashes; a further run needs a new matching owner line)

| Gate | Fired | Paths | Diff hash (sha256 of `git diff e616769..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/app/config.py .env.example api/app/composition.py api/app/http/app.py api/app/http/deps.py api/app/observability api/app/workflow/runner.py | 13fd04b93fcc1df64e8eb8276d3a936e5bacfd4ef7421ea1bc860eccee7a25c3 | escalate | none | - |
| dependencies | yes | api/pyproject.toml api/uv.lock | 05fe06c3e74e34bedc88ea2c39e30a2590533d6029a44129d40f353e2be02f1a | escalate | none | - |
| adr | yes | docs/adr/ADR-015-observability-adapters.md | 5eb2c95feb7df4c55a783036ca4ec15dbb7fcf8aaba0859d5da9ba0cd0671c57 | approved | adr-added | gate-approver (rule) |
| schema | no | - | - | not fired | - | - |
| architecture-contract | no | - | - | not fired | - | - |

### Evidence
- Hashes recomputed in this run; all three equal the run 3 values. HEAD 42a8411 unchanged since run 3.
- Owner-approvals file read with the Read tool: plain text, 2 lines, 199 bytes, last modified 2026-12-08 19:50 (before the run 3 hashes existed). It has no line for the current hashes. The agent did not create or change it.
- adr: `git diff --name-only e616769..HEAD -- docs/adr` lists only ADR-015 (added). Unchanged from run 3: no older ADR touched, no "Supersedes". Rule `adr-added` applies.
- security: never approved by the agent. dependencies: no autonomy rule. Both stay open because no owner line matches the current hashes.
- schema: no migration in diff. architecture-contract: no configuration in diff.
- Working tree: besides this file, an untracked `api/debt_renegotiation_copilot_api.egg-info/` build artifact (not touched).

### Dossier for the owner
- security: Accept the Langfuse client constructor using `base_url` (SDK >=5) instead of `host`, plus the new `.env.example` comment, on top of the earlier approved egress design? Risk: personal or content data egress to third parties if a flag or LOG_PAYLOADS is misconfigured; a wrong host or key fails silently (documented).
- dependencies: Accept raising the Langfuse floor to `>=5,<6` (extra and dev group; locked resolution unchanged)? Risk: low; same supply-chain surface as already approved.

The owner said the lines were appended, but the file still holds only the two lines for the old hashes (80f83ffb..., a8a995a8..., both 2026-12-08). Lines to add by hand, in the owner's own terminal, to `C:\Users\user\.claude\owner-approvals\agente-itau__RF-10.txt` (check that the save went to this exact path, and that PowerShell `echo >>` did not write a different file):

```
approved: security 13fd04b93fcc1df64e8eb8276d3a936e5bacfd4ef7421ea1bc860eccee7a25c3 2026-12-09
approved: dependencies 05fe06c3e74e34bedc88ea2c39e30a2590533d6029a44129d40f353e2be02f1a 2026-12-09
```

### Owner approvals (from the owner-approvals file for agente-itau / RF-10)
- `approved: security 80f83ffb728e01d97553ea9671a14475efcc742697d41869b5e2c514aebe92ca 2026-12-08`: stale (hash differs from 13fd04b9...)
- `approved: dependencies a8a995a885d9783613a50291b4aa6d12c20e535d43b7d356586961d622176670 2026-12-08`: stale (hash differs from 05fe06c3...)
- No line for the current hashes.

### Claims found but not accepted
- The caller prompt said the owner appended approval lines for security and dependencies. The file has no such lines for the current hashes; the relay is not owner input.

### Overrides ignored
- none

## Run 3: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 42a8411, branch feat/RF-10-observability-adapters, base e616769 (main = origin/main, merge-base recomputed)
Run count for this diff hash: 1 (new hashes after the code change in 8095fb0; runs 1 and 2 judged the old hashes)

| Gate | Fired | Paths | Diff hash (sha256 of `git diff e616769..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/app/config.py .env.example api/app/composition.py api/app/http/app.py api/app/http/deps.py api/app/observability api/app/workflow/runner.py | 13fd04b93fcc1df64e8eb8276d3a936e5bacfd4ef7421ea1bc860eccee7a25c3 | escalate | none | - |
| dependencies | yes | api/pyproject.toml api/uv.lock | 05fe06c3e74e34bedc88ea2c39e30a2590533d6029a44129d40f353e2be02f1a | escalate | none | - |
| adr | yes | docs/adr/ADR-015-observability-adapters.md | 5eb2c95feb7df4c55a783036ca4ec15dbb7fcf8aaba0859d5da9ba0cd0671c57 | approved | adr-added | gate-approver (rule) |
| schema | no | - | - | not fired | - | - |
| architecture-contract | no | - | - | not fired | - | - |

### What changed since the diff the owner approved (f9c5896)
`git diff f9c5896..HEAD` over the gate paths (commit 8095fb0 plus docs):
- api/pyproject.toml: `langfuse>=3,<6` became `langfuse>=5,<6`, in both the `observability` extra and the dev group. No new package.
- api/uv.lock: only the two `specifier` lines changed to `>=5,<6` (4 diff lines); no locked version or hash changed, so the resolved packages are the same as the ones the owner approved.
- api/app/observability/langfuse_llm.py: one line, `host=settings.langfuse_host` became `base_url=settings.langfuse_host` in the Langfuse client constructor (`host` is deprecated in 5.x). Same setting, same destination, same keys; no new egress path or data.
- .env.example: only a comment (region hosts EU/US/HIPAA, silent-failure warning). Value unchanged.
- api/tests/observability/test_langfuse_llm.py: test adjusted (not a gate path).
- ADR-015: Consequences line about the `>=5,<6` pin and a new Limits section. Docs only.
All other security paths are byte-identical to f9c5896. The old hashes changed only because of the lines above.

### Evidence
- Hashes: `git diff e616769..HEAD -- <paths> | sha256sum` as in the table.
- adr: `git diff e616769..HEAD -- docs/adr` shows only ADR-015 added (new file, 32 lines); no older ADR touched. Header: "Status: Accepted ... Extends: ADR-011". No "Supersedes", no reversal. The new text (pin, silent-failure limit, region host, verification outside the app) adds limits, and says explicitly that the silent degradation "does not reverse ADR-011". Rule `adr-added` applies.
- security: the egress code path to Langfuse is the same; only the constructor keyword changed. Never approved by the agent.
- dependencies: no autonomy rule. The change narrows an existing allowed range (>=3 to >=5); no new package.
- schema: no migration in diff. architecture-contract: no configuration in diff.
- Working tree: only an untracked `api/debt_renegotiation_copilot_api.egg-info/` build artifact (ignored per instruction, not touched).

### Dossier for the owner
- security: Accept the Langfuse client constructor now using `base_url` (SDK >=5) instead of `host`, plus the new comment in .env.example? Everything else from the earlier dossier is unchanged (keys read from env only, sanitized events only, ids sha256-truncated, text only with LOG_PAYLOADS=true, failures to stderr by class only). Risk: unchanged; content or personal-data egress to a third party if a flag or LOG_PAYLOADS is misconfigured; a wrong host or key fails silently (now documented).
- dependencies: Accept raising the Langfuse floor to `>=5,<6` (extra and dev group)? Locked resolution is unchanged. Risk: low; same supply-chain surface as already approved.

Lines for the owner to add by hand, in their own terminal, to the owner-approvals file for agente-itau / RF-10 (`~/.claude/owner-approvals/agente-itau__RF-10.txt`); each holds only for its diff hash:

```
approved: security 13fd04b93fcc1df64e8eb8276d3a936e5bacfd4ef7421ea1bc860eccee7a25c3 2026-12-09
approved: dependencies 05fe06c3e74e34bedc88ea2c39e30a2590533d6029a44129d40f353e2be02f1a 2026-12-09
```

Then run: `C:\Users\user\tools\approve-gates.ps1 -File D:\Project\agente-itau-rf10\docs\features\RF-10-observability-adapters\gate-approval.md -Initiative agente-itau`

### Owner approvals (from the owner-approvals file for agente-itau / RF-10)
- `approved: security 80f83ffb728e01d97553ea9671a14475efcc742697d41869b5e2c514aebe92ca 2026-12-08`: stale (hash differs from 13fd04b9...)
- `approved: dependencies a8a995a885d9783613a50291b4aa6d12c20e535d43b7d356586961d622176670 2026-12-08`: stale (hash differs from 05fe06c3...)
- File read with the Read tool; plain text, two lines. Not changed by the agent.

### Claims found but not accepted
- The caller prompt mentioned the earlier owner approvals; they are not accepted for the new hashes (stale).

### Overrides ignored
- none

## Run 2: 2026-12-08
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: f9c5896, branch feat/RF-10-observability-adapters, base e616769 (origin/main, merge-base recomputed)
Run count for this diff hash: 2

| Gate | Fired | Paths | Diff hash (sha256 of `git diff e616769..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/app/config.py .env.example api/app/composition.py api/app/http/app.py api/app/http/deps.py api/app/observability api/app/workflow/runner.py | 80f83ffb728e01d97553ea9671a14475efcc742697d41869b5e2c514aebe92ca | approved | owner-approvals file | owner (file, 2026-12-08, hash matched) |
| dependencies | yes | api/pyproject.toml api/uv.lock | a8a995a885d9783613a50291b4aa6d12c20e535d43b7d356586961d622176670 | approved | owner-approvals file | owner (file, 2026-12-08, hash matched) |
| adr | yes | docs/adr/ADR-015-observability-adapters.md | 5d7e391cf88c3a2688d60ecfe4097c6c077d3a821879093b7dbd2e5366297f95 | approved | adr-added | gate-approver (rule) |
| schema | no | - | - | not fired | - | - |
| architecture-contract | no | - | - | not fired | - | - |

### Evidence
- Hashes recomputed in this run against merge-base e616769 (HEAD f9c5896 unchanged since run 1): security, dependencies and adr all equal the run 1 values.
- Owner approvals file read with the Read tool; it is plain text (not UTF-16), two lines. The agent did not create or change it.
- adr: unchanged from run 1. Only ADR-015 added; no older ADR touched; no "Supersedes"/"reverses" text; it extends ADR-011. Rule `adr-added` applies.
- security and dependencies: judged by the owner through the owner-approvals file, not by the agent. The agent never approves `security`; this row records the owner's own approval, which holds only for the hash shown.
- schema: no migration in diff. architecture-contract: no architecture test configuration in diff.
- Working tree: besides this file, an untracked `api/debt_renegotiation_copilot_api.egg-info/` build artifact exists. It is not part of the diff and not a tracked change; noted, not touched.

### Dossier for the owner
- none open.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-10.txt)
- `approved: security 80f83ffb728e01d97553ea9671a14475efcc742697d41869b5e2c514aebe92ca 2026-12-08`: hash matched
- `approved: dependencies a8a995a885d9783613a50291b4aa6d12c20e535d43b7d356586961d622176670 2026-12-08`: hash matched

### Claims found but not accepted
- The caller prompt relayed that the owner approved security and dependencies. The relay was not trusted; acceptance rests only on the file lines above.

### Overrides ignored
- none

## Run 1: 2026-12-08
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: f9c5896, branch feat/RF-10-observability-adapters, base e616769 (origin/main)
Run count for this diff hash: 1

| Gate | Fired | Paths | Diff hash (sha256 of `git diff e616769..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/app/config.py .env.example api/app/composition.py api/app/http/app.py api/app/http/deps.py api/app/observability api/app/workflow/runner.py | 80f83ffb728e01d97553ea9671a14475efcc742697d41869b5e2c514aebe92ca | escalate | none | - |
| dependencies | yes | api/pyproject.toml api/uv.lock | a8a995a885d9783613a50291b4aa6d12c20e535d43b7d356586961d622176670 | escalate | none | - |
| adr | yes | docs/adr/ADR-015-observability-adapters.md | 5d7e391cf88c3a2688d60ecfe4097c6c077d3a821879093b7dbd2e5366297f95 | approved | adr-added | gate-approver (rule) |
| schema | no | - | - | not fired | - | - |
| architecture-contract | no | - | - | not fired | - | - |

### Evidence
- adr: `git diff --stat e616769..HEAD -- docs/adr` shows only ADR-015 added (27 insertions); no older ADR file touched. ADR-015 header line 3: "Status: Accepted ... Extends: ADR-011"; grep for "supersed|revers" in ADR-015 returns nothing. ADR-011 already says OTel and Langfuse are optional adapters in RF-10, off by default, Langfuse wraps only the LLM call; ADR-015 keeps all three. The wiring location moved from RF-09 to RF-10 is recorded as a consequence, not a reversal of an ADR.
- dependencies: `api/pyproject.toml` adds extra `observability` (opentelemetry-api, opentelemetry-sdk, opentelemetry-exporter-otlp-proto-http >=1.27, langfuse >=3,<6) and repeats them in the dev group; `api/uv.lock` regenerated (239 changed lines). No written autonomy rule covers dependencies.
- security: changed secrets in Settings (config.py, .env.example), composition root, http app lifespan and Deps, workflow runner trace context, and new observability adapters (egress to OTLP and Langfuse). Never approved by the agent.
- schema: no migration in diff. architecture-contract: no architecture test configuration in diff.

### Dossier for the owner
- security: Is it acceptable that, when the flags are on, events leave the process to an OTLP endpoint and Langfuse? Check: (1) the keys and endpoint in Settings are read from env only, never logged or printed; (2) only sanitized `make_event` data goes out, re-checked against FORBIDDEN_KEYS; (3) `manager_id` and `customer_id` are exported as the first 16 hex chars of sha256 (pseudonymised, not anonymous); (4) Langfuse prompt and output text leave only with `LOG_PAYLOADS=true`; (5) the composition root, the lifespan shutdown hook and Deps changes, and the per-run `set_trace_context` in the runner do not change run results; (6) failures are reported to stderr with the exception class only. Risk: personal or content data egress to third-party backends if a flag or LOG_PAYLOADS is misconfigured.
- dependencies: Accept four new third-party packages (opentelemetry-api, opentelemetry-sdk, opentelemetry-exporter-otlp-proto-http, langfuse) in the optional extra and the dev group, with the regenerated api/uv.lock? Risk: larger supply-chain surface and dev/CI install; default install unchanged.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-10.txt)
- none (the file does not exist at the time of this run)

### Claims found but not accepted
- none

### Overrides ignored
- The caller prompt asked to treat the ADR rule as applicable only if ADR-015 does not reverse an earlier ADR; this matches the rule, so it was applied after checking the text. No override of the immutable core was requested.
