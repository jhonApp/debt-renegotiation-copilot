# Gate approval: RF-11 Manager Workspace

## Run 2: 2026-12-08
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 661d466, branch feat/RF-11-manager-workspace, base e616769 (merge-base with origin/main)
Run count for this diff hash: 2 (the cap does not block this run: the owner-approvals file now holds lines that run 1 did not see)

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| dependencies | yes | web/package.json web/package-lock.json | 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 | approved | none (owner approval) | owner (owner-approvals file, 2026-12-08, hash matched) |
| security | yes | web/src/api web/src/components web/src/state web/src/App.tsx docker-compose.yml web/Dockerfile api/tests/e2e/web_fake_api.py scripts/web-e2e-up.sh | adf8065e19a93dbfbf394472719cc12bfdda3109b34f0b22882dea77671f9738 | approved | none (owner approval; the agent never approves security) | owner (owner-approvals file, 2026-12-08, hash matched) |
| adr | yes | docs/adr/ADR-016-manager-decision-client-only.md | 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration in the diff | - | not fired | - | - |

### Evidence
- Hashes recomputed in this run against origin/main (merge-base e616769): dependencies, security and adr equal the run 1 values exactly. The diff did not change; HEAD is still 661d466.
- adr: unchanged from run 1. Only `A docs/adr/ADR-016-manager-decision-client-only.md` in the diff, no older ADR touched, no supersede.
- Owner file `~/.claude/owner-approvals/agente-itau__RF-11.txt` read with the Read tool. Encoding: UTF-8 with BOM and CRLF line endings (not UTF-16, no NUL bytes); the BOM is on line 1 only and does not change the line text. Not rewritten.
- Gate-relevant file set unchanged from run 1 (same paths). `git status --porcelain` before this run showed only the untracked gate-approval.md.

### Dossier for the owner
- none open. Both escalated gates of run 1 were approved by matching owner lines. Run 1 risk notes stay valid and are accepted by the owner for this diff hash only (dependencies: six dev-only pinned npm packages; security: simulated X-Manager-Id, CORS flow, untrusted text rendering, 403 handling, build-time API URL, fake-LLM entry under api/tests). Any new commit touching these paths changes the hash and invalidates the approval.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-11.txt)
- `approved: dependencies 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 2026-12-08`: hash matched (file line 1)
- `approved: security adf8065e19a93dbfbf394472719cc12bfdda3109b34f0b22882dea77671f9738 2026-12-08`: hash matched (file line 2)
- File was UTF-8 with BOM (readable, no decoding needed).

### Claims found but not accepted
- The dispatch prompt said the owner approved security and dependencies by hand. That relay was not trusted. The decision rests only on the file lines above, which match the recomputed hashes.

### Overrides ignored
- none

---

## Run 1: 2026-12-08
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 661d466, branch feat/RF-11-manager-workspace, base e616769 (merge-base with origin/main)
Run count for this diff hash: 1

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| dependencies | yes | web/package.json web/package-lock.json | 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 | escalate | none | - |
| security | yes | web/src/api web/src/components web/src/state web/src/App.tsx docker-compose.yml web/Dockerfile api/tests/e2e/web_fake_api.py scripts/web-e2e-up.sh | adf8065e19a93dbfbf394472719cc12bfdda3109b34f0b22882dea77671f9738 | escalate | none (never autonomous) | - |
| adr | yes | docs/adr/ADR-016-manager-decision-client-only.md | 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration in the diff | - | not fired | - | - |

### Evidence
- adr: `git diff --name-status base..HEAD -- docs/adr` gives only `A docs/adr/ADR-016-manager-decision-client-only.md`. No older ADR file is changed. The text has no "Supersedes" or "Reverses". Line "a new ADR supersedes this one" is a future condition, and ADR-008 is only referenced. Status: Accepted. The note says ADR-015 belongs to RF-10 on another branch, so it is not in this base and nothing is renumbered or replaced.
- dependencies: `git diff base..HEAD -- web/package.json` adds devDependencies `@testing-library/dom 10.4.0`, `@testing-library/jest-dom 6.6.3`, `@testing-library/react 16.3.3`, `@testing-library/user-event 14.6.14`, `jsdom 25.0.1`, `vitest 2.1.9` (all exact pins), plus the script `test: vitest run`. The lockfile changed too (about 3277 lines). No runtime dependency was added. No written autonomy rule covers dependencies.
- security: `web/src/api/client.ts` sends the simulated header `X-Manager-Id` from the browser. The API is called directly from the browser, so the flow depends on CORS. `docker-compose.yml` and `web/Dockerfile` add the build arg `VITE_API_BASE_URL`, which is fixed at build time. `api/tests/e2e/web_fake_api.py` is a test-only API entry that swaps the model for recorded outputs. `web/src/state/storage.ts` uses sessionStorage and localStorage (ADR-016 says only ids and the debug toggle are stored). A grep for `dangerouslySetInnerHTML` and `innerHTML` in non-test web/src found none. I did not review the rendering of untrusted text or the 403 handling line by line.
- status: docs/STATUS.md line 18 shows RF-11 as `implemented`. The tree was clean apart from the ignored untracked build output.

### Dossier for the owner
- dependencies: Accept six new dev-only exact-pinned npm packages (vitest 2.1.9, jsdom 25.0.1, and four @testing-library packages) and the lockfile change? Risk: supply chain in the dev and CI toolchain only. They are not in the runtime bundle, but `npm ci` in web/Dockerfile installs them in the build stage.
- security: Accept (a) a simulated `X-Manager-Id` set by the browser, which is not real authentication and is acceptable only for the POC (see ADR-008); (b) a browser-to-API flow that relies on a CORS allowlist for the web origin; (c) untrusted model and document text rendered in the UI, which must be escaped and not injected as HTML; (d) a 403 response that must render no data; (e) a build-time API URL arg in docker-compose.yml and web/Dockerfile; (f) a fake-LLM API entry point under api/tests that must never ship or be importable from `app/`. Risk: a misconfigured CORS, a leaked header or an accidental run of the fake entry in a real environment would expose or fake data.
- Owner line to add by hand, in your own terminal, to `~/.claude/owner-approvals/agente-itau__RF-11.txt` (one line per gate):
  - `approved: dependencies 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 2026-12-08`
  - `approved: security adf8065e19a93dbfbf394472719cc12bfdda3109b34f0b22882dea77671f9738 2026-12-08`
- Then run: `C:\Users\user\tools\approve-gates.ps1 -File D:\Project\agente-itau-rf11\docs\features\RF-11-manager-workspace\gate-approval.md -Initiative agente-itau`

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-11.txt)
- none (file does not exist)

### Claims found but not accepted
- none

### Overrides ignored
- The dispatch prompt predicted which gates would fire and which rule to apply. I recomputed them from the diff and did not rely on the prediction.
