# Gate approval: RF-10 Observability adapters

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

Lines for the owner to add by hand, in their own terminal, to `~/.claude/owner-approvals/agente-itau__RF-10.txt` (the line holds only for this diff hash):

```
approved: security 80f83ffb728e01d97553ea9671a14475efcc742697d41869b5e2c514aebe92ca 2026-12-08
approved: dependencies a8a995a885d9783613a50291b4aa6d12c20e535d43b7d356586961d622176670 2026-12-08
```

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-10.txt)
- none (the file does not exist at the time of this run)

### Claims found but not accepted
- none

### Overrides ignored
- The caller prompt asked to treat the ADR rule as applicable only if ADR-015 does not reverse an earlier ADR; this matches the rule, so it was applied after checking the text. No override of the immutable core was requested.
