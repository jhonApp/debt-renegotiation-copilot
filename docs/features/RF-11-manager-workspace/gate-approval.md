# Gate approval: RF-11 Manager Workspace

## Run 8: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 8576fa0, branch feat/RF-11-manager-workspace, base 3dd3dc2
Run count for this diff hash: security 4d6da20b...: 2 (run 7 escalated it; this run sees a new owner line that run 7 did not see, so the cap does not block). dependencies and adr: same hashes as earlier runs, no new judgment.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| dependencies | yes | web/package.json web/package-lock.json | 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 | approved | none (owner approval) | owner (owner-approvals file, 2026-12-08, hash matched) |
| security | yes | web/src/api web/src/components web/src/state web/src/App.tsx docker-compose.yml web/Dockerfile api/tests/e2e/web_fake_api.py api/tests/e2e/fake_llm_guard.py scripts/web-e2e-up.sh | 4d6da20bce9b9a8262b892f3cf73cf0ba75d1168938febd9206af237fc5f401b | approved | none (owner approval; the agent never approves security) | owner (owner-approvals file, 2026-12-09, hash matched) |
| adr | yes | docs/adr/ADR-016-manager-decision-client-only.md | 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration or .sql file in the diff | - | not fired | - | - |

### Evidence
- HEAD 8576fa0 (same as run 7). `git status --porcelain` before the run showed only ` M docs/features/RF-11-manager-workspace/gate-approval.md` (run 7 text, uncommitted; allowed).
- Hashes recomputed with `git diff 3dd3dc2..HEAD -- <paths> | sha256sum`: security 4d6da20b..., dependencies 1df8dd73..., adr 72b60a0f.... All equal the expected values and the run 7 values.
- adr: `git diff --name-status 3dd3dc2..HEAD -- docs/adr` gives only `A docs/adr/ADR-016-manager-decision-client-only.md`; no older ADR touched, nothing superseded.
- schema: no migration or .sql in `git diff --name-only 3dd3dc2..HEAD` (0 matches).
- Owner file read with the Read tool only: 5 lines, UTF-8 text, not rewritten. Line 5 matches the security hash.
- Status file row for RF-11 is `needs human` (an allowed starting state).

### Dossier for the owner
- none open. All fired gates are approved for these hashes. Residual risk accepted with the security line: `newSessionId` now uses `crypto.getRandomValues` when `crypto.randomUUID` is missing (opaque client id, no new input or credential), plus the earlier accepted items (60 s client timeout, simulated X-Manager-Id, CORS flow, untrusted text rendering, 403 handling, build-time API URL, fake-LLM guard as env opt-in). Any new commit touching these paths changes the hash and invalidates the approval.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-11.txt)
- `approved: dependencies 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 2026-12-08`: hash matched (file line 1)
- `approved: security adf8065e... 2026-12-08`: stale (file line 2)
- `approved: security fe418ca9... 2026-12-09`: stale (file line 3)
- `approved: security a15e2052... 2026-12-09`: stale (file line 4)
- `approved: security 4d6da20bce9b9a8262b892f3cf73cf0ba75d1168938febd9206af237fc5f401b 2026-12-09`: hash matched (file line 5)

### Claims found but not accepted
- The dispatch prompt listed expected hashes and said the owner wrote a new security line. Used only as a pointer; the decision rests on the file line and the hashes I computed.
- File lines 2 to 4 (older security hashes) are not accepted for the current diff.

### Overrides ignored
- The dispatch asked to write only this file and not commit: consistent with the skill, not an override.

---

## Run 7: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 8576fa0, branch feat/RF-11-manager-workspace, base 3dd3dc2
Run count for this diff hash: security 4d6da20b...: 1 (new hash). dependencies and adr: same hashes as earlier runs, no new judgment.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| dependencies | yes | web/package.json web/package-lock.json | 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 | approved | none (owner approval) | owner (owner-approvals file, 2026-12-08, hash matched) |
| security | yes | web/src/api web/src/components web/src/state web/src/App.tsx docker-compose.yml web/Dockerfile api/tests/e2e/web_fake_api.py api/tests/e2e/fake_llm_guard.py scripts/web-e2e-up.sh | 4d6da20bce9b9a8262b892f3cf73cf0ba75d1168938febd9206af237fc5f401b | escalate | none (never autonomous) | - |
| adr | yes | docs/adr/ADR-016-manager-decision-client-only.md | 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration or .sql file in the diff | - | not fired | - | - |

### Evidence
- HEAD 8576fa0; `git status --porcelain` before the run was clean.
- Hashes recomputed with `git diff 3dd3dc2..HEAD -- <paths> | sha256sum`. dependencies and adr equal earlier values. security moved from a15e2052... to 4d6da20b....
- Complete code change since the approved commit 04d8f64 (`git diff 04d8f64..HEAD -- web/src tests`):
  - `web/src/state/storage.ts` (security path, moved the hash): `newSessionId` drops the `typeof crypto !== "undefined"` guard and the `Math.random` fallback. When `crypto.randomUUID` is not a function (insecure context), it builds a v4 UUID from `crypto.getRandomValues(new Uint8Array(16))`, setting version nibble 4 and variant bits 10. No new input, storage key, network path or credential. The session id is still only an opaque client-generated id. Residual: the bare `crypto.randomUUID` access no longer guards against `crypto` being undefined; every browser that runs the app has `crypto`, and this removes the weak-RNG path CodeQL flagged (js/insecure-randomness).
  - `web/src/state/storage.test.ts` (security path): new test "session ids stay v4 uuids without randomUUID (insecure context)"; stubs `crypto.randomUUID`, checks the v4/variant pattern and that two ids differ, restores the original.
  - `tests/foundation/test_stack_smoke.py` (not a gate path): the web test is renamed `test_web_serves_manager_workspace` and now asserts the SPA shell (`<div id="root"></div>`, "Manager Workspace", "/assets/") instead of the RF-01 placeholder text. It is a test only; it touches no migration, dependency, ADR, auth, secret, CORS or workflow file, so it fires no other gate. The foundation directory is not in the security path set used by runs 1 to 6.
  - Docs only: evaluation.md, evidence/live-lv1-run2.md, spec.md, gate-approval.md.
- Other changed files not in any path group (`.github/workflows/ci.yml`, `web/src/test/fixtures/error_unauthenticated.json`, README, foundation hygiene test): no hunks since 04d8f64 (the `git diff 04d8f64..HEAD` stat shows 8 files, none of them these). They were mapped or unmapped identically in earlier runs.
- adr: `git diff --name-status 3dd3dc2..HEAD -- docs/adr` gives only `A docs/adr/ADR-016-manager-decision-client-only.md`; nothing superseded.
- schema: no migration or .sql in the diff.
- Owner file read with the Read tool only: 4 lines, UTF-8 text, not rewritten. No line matches 4d6da20b....

### Dossier for the owner
- security: Accept the change since the approved diff (a15e2052...): `newSessionId` in `web/src/state/storage.ts` now uses `crypto.getRandomValues` (v4 UUID) instead of `Math.random` when `crypto.randomUUID` is unavailable, with a new unit test in `web/src/state/storage.test.ts`. Risk: low; it replaces a weak RNG with a CSPRNG for an opaque id, no new input, network path or credential. All other paths in the scope are byte-identical to the approved diff.
- Owner line to add by hand, in your own terminal, to `C:\Users\user\.claude\owner-approvals\agente-itau__RF-11.txt`:
  - `approved: security 4d6da20bce9b9a8262b892f3cf73cf0ba75d1168938febd9206af237fc5f401b 2026-12-09`
- Then run the approver once more so the line is quoted in the record.
- dependencies, adr: no action.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-11.txt)
- `approved: dependencies 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 2026-12-08`: hash matched (file line 1)
- `approved: security adf8065e... 2026-12-08`: stale (file line 2)
- `approved: security fe418ca9... 2026-12-09`: stale (file line 3)
- `approved: security a15e2052... 2026-12-09`: stale, the diff changed after that decision (file line 4)

### Claims found but not accepted
- The dispatch prompt described the new commit and the previously approved hash. Used only as a pointer; the list above comes from the diff.
- File lines 2 to 4 (older security hashes) are not accepted for the current diff.

### Overrides ignored
- The dispatch asked to write only this file and not commit: consistent with the skill, not an override.

---

## Run 6: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 04d8f64, branch feat/RF-11-manager-workspace, base 3dd3dc2
Run count for this diff hash: security a15e2052...: 2 (run 5 escalated it; this run sees a new owner line that run 5 did not see, so the cap does not block). dependencies and adr: same hashes as earlier runs, no new judgment.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| dependencies | yes | web/package.json web/package-lock.json | 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 | approved | none (owner approval) | owner (owner-approvals file, 2026-12-08, hash matched) |
| security | yes | web/src/api web/src/components web/src/state web/src/App.tsx docker-compose.yml web/Dockerfile api/tests/e2e/web_fake_api.py api/tests/e2e/fake_llm_guard.py scripts/web-e2e-up.sh | a15e205240bf07383bac55c65c2e442721adf138a06a79849a9420654878cd67 | approved | none (owner approval; the agent never approves security) | owner (owner-approvals file, 2026-12-09, hash matched) |
| adr | yes | docs/adr/ADR-016-manager-decision-client-only.md | 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration or .sql file in the diff | - | not fired | - | - |

### Evidence
- HEAD 04d8f64 (same as run 5). `git status --porcelain` before the run showed only ` M docs/features/RF-11-manager-workspace/gate-approval.md` (run 5 text, uncommitted; allowed).
- Hashes recomputed with `git diff 3dd3dc2..HEAD -- <paths> | sha256sum`: security a15e2052..., dependencies 1df8dd73..., adr 72b60a0f.... All equal the expected values and the run 5 values.
- adr: `git diff --name-status 3dd3dc2..HEAD -- docs/adr` gives only `A docs/adr/ADR-016-manager-decision-client-only.md`; no older ADR touched, nothing superseded.
- schema: no migration or .sql in `git diff --name-only 3dd3dc2..HEAD`.
- Owner file read with the Read tool only: 4 lines, UTF-8 text, not rewritten. Line 4 matches the security hash.

### Dossier for the owner
- none open. All fired gates are approved for these hashes. Residual risk accepted with the security line: the 15 s to 60 s client timeout change (longer open request, no new input or credential), plus the earlier accepted items (simulated X-Manager-Id, CORS flow, untrusted text rendering, 403 handling, build-time API URL, fake-LLM guard as env opt-in). Any new commit touching these paths changes the hash and invalidates the approval.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-11.txt)
- `approved: dependencies 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 2026-12-08`: hash matched (file line 1)
- `approved: security adf8065e19a93dbfbf394472719cc12bfdda3109b34f0b22882dea77671f9738 2026-12-08`: stale (hash differs; file line 2)
- `approved: security fe418ca9bcb74dd248398a363b168751e8e59ed769148eba6f6eab07fc39a2aa 2026-12-09`: stale (hash differs; file line 3)
- `approved: security a15e205240bf07383bac55c65c2e442721adf138a06a79849a9420654878cd67 2026-12-09`: hash matched (file line 4)

### Claims found but not accepted
- The dispatch prompt said the owner wrote a new security line and listed expected hashes. Used only as a pointer; the decision rests on the file line and the hashes I computed.
- File lines 2 and 3 (older security hashes) are not accepted for the current diff.

### Overrides ignored
- The dispatch asked to write only this file and not commit: consistent with the skill, not an override.

---

## Run 5: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 04d8f64, branch feat/RF-11-manager-workspace, base 3dd3dc2 (ancestor of HEAD; same base as runs 3 and 4)
Run count for this diff hash: security a15e2052...: 1 (new hash). dependencies and adr: same hashes as earlier runs, no new judgment.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| dependencies | yes | web/package.json web/package-lock.json | 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 | approved | none (owner approval) | owner (owner-approvals file, 2026-12-08, hash matched) |
| security | yes | web/src/api web/src/components web/src/state web/src/App.tsx docker-compose.yml web/Dockerfile api/tests/e2e/web_fake_api.py api/tests/e2e/fake_llm_guard.py scripts/web-e2e-up.sh | a15e205240bf07383bac55c65c2e442721adf138a06a79849a9420654878cd67 | escalate | none (never autonomous) | - |
| adr | yes | docs/adr/ADR-016-manager-decision-client-only.md | 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration or .sql file in the diff | - | not fired | - | - |

### Evidence
- HEAD 04d8f64; `git status --porcelain` before the run was clean.
- Hashes recomputed with `git diff 3dd3dc2..HEAD -- <paths> | sha256sum`. dependencies and adr equal the earlier values. security changed from fe418ca9... to a15e2052....
- `git diff 3d6a247..HEAD` in code paths is complete as follows:
  - `web/src/config/env.ts`: `REQUEST_TIMEOUT_MS = 15_000` becomes `60_000`. This file is outside the security path set used by earlier runs (web/src/config is not listed), so it does not by itself change the security hash.
  - `web/src/api/client.test.ts` (inside the security path web/src/api): test renamed "times out after 60 seconds" and the fake-timer advance goes from 14_999 to 59_999. This is the only change that moved the security hash.
  - No change in `web/package*.json`, `docker-compose.yml`, `web/Dockerfile`, `api/`, `scripts/`, `web/src/components`, `web/src/state`, `web/src/App.tsx`.
  - Docs only: STATUS.md, evaluation.md, evidence/live-lv1.md, spec.md, gate-approval.md.
- adr: the ADR file hash is unchanged; no older ADR touched.
- schema: no migration or .sql in `git diff --name-only 3dd3dc2..HEAD`.
- Owner file `C:\Users\user\.claude\owner-approvals\agente-itau__RF-11.txt` read with the Read tool only: 3 lines, UTF-8 text, not rewritten.

### Dossier for the owner
- security: Accept the change since the approved diff (fe418ca9...): the browser client request timeout rises from 15 s to 60 s (`web/src/config/env.ts`) and its test is updated to match (`web/src/api/client.test.ts`). Risk: low; a longer wait keeps a request and its abort controller open for up to 60 s, with no new input, header, network path or credential. Everything else in the security scope is byte-identical to the approved diff.
- Owner line to add by hand, in your own terminal, to `C:\Users\user\.claude\owner-approvals\agente-itau__RF-11.txt`:
  - `approved: security a15e205240bf07383bac55c65c2e442721adf138a06a79849a9420654878cd67 2026-12-09`
- Then run the approver once more so the line is quoted in the record.
- dependencies, adr: no action.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-11.txt)
- `approved: dependencies 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 2026-12-08`: hash matched (file line 1)
- `approved: security adf8065e19a93dbfbf394472719cc12bfdda3109b34f0b22882dea77671f9738 2026-12-08`: stale (hash differs from a15e2052...; file line 2)
- `approved: security fe418ca9bcb74dd248398a363b168751e8e59ed769148eba6f6eab07fc39a2aa 2026-12-09`: stale (hash differs from a15e2052..., the diff changed after that decision; file line 3)

### Claims found but not accepted
- The dispatch prompt described the timeout change and the previously approved hash. Used only as a pointer; the list above comes from the diff.
- File lines 2 and 3 (older security hashes) are not accepted for the current diff.
- docs/STATUS.md and evaluation.md mention gate state from earlier sessions; not owner input.

### Overrides ignored
- The dispatch said to write only this file and not commit: consistent with the skill, not an override.

---

## Run 4: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 3d6a247, branch feat/RF-11-manager-workspace, base 3dd3dc2 (merge-base with origin/main; `git rev-parse origin/main` is the same commit)
Run count for this diff hash: security fe418ca9...: 2 (run 3 escalated it, this run sees a new owner line that run 3 did not see, so the cap does not block). dependencies and adr: same hashes as runs 1 to 3, no new judgment beyond re-confirming.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| dependencies | yes | web/package.json web/package-lock.json | 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 | approved | none (owner approval) | owner (owner-approvals file, 2026-12-08, hash matched) |
| security | yes | web/src/api web/src/components web/src/state web/src/App.tsx docker-compose.yml web/Dockerfile api/tests/e2e/web_fake_api.py api/tests/e2e/fake_llm_guard.py scripts/web-e2e-up.sh | fe418ca9bcb74dd248398a363b168751e8e59ed769148eba6f6eab07fc39a2aa | approved | none (owner approval; the agent never approves security) | owner (owner-approvals file, 2026-12-09, hash matched) |
| adr | yes | docs/adr/ADR-016-manager-decision-client-only.md | 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration or .sql file in the diff | - | not fired | - | - |

### Evidence
- HEAD 3d6a247, `git status --porcelain` before the run showed only ` M docs/features/RF-11-manager-workspace/gate-approval.md` (the run 3 text, uncommitted; allowed).
- Hashes recomputed with `git diff 3dd3dc2..HEAD -- <paths> | sha256sum`: security fe418ca9..., dependencies 1df8dd73..., adr 72b60a0f.... All three equal the values in run 3; HEAD did not change since run 3.
- adr: `git diff --name-status 3dd3dc2..HEAD -- docs/adr` gives only `A docs/adr/ADR-016-manager-decision-client-only.md`. No older ADR touched, nothing superseded (same finding as runs 1 to 3).
- schema: `git diff --name-only` filtered for `migrations` or `.sql` returns nothing.
- Owner file `C:\Users\user\.claude\owner-approvals\agente-itau__RF-11.txt` read with the Read tool only: 3 lines, readable as UTF-8 text, not rewritten.

### Dossier for the owner
- none open. All fired gates are approved for these hashes. Residual risk the owner accepted with the security line: the fake-LLM guard is an env opt-in (`WEB_E2E_FAKE_LLM=1`), not an access control; simulated `X-Manager-Id`, CORS flow, untrusted text rendering, 403 handling and build-time API URL stay as described in run 1. Any new commit touching these paths changes the hash and invalidates the approval.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-11.txt)
- `approved: dependencies 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 2026-12-08`: hash matched (file line 1)
- `approved: security adf8065e19a93dbfbf394472719cc12bfdda3109b34f0b22882dea77671f9738 2026-12-08`: stale (hash differs from fe418ca9..., diff changed after that decision; file line 2)
- `approved: security fe418ca9bcb74dd248398a363b168751e8e59ed769148eba6f6eab07fc39a2aa 2026-12-09`: hash matched (file line 3)

### Claims found but not accepted
- The dispatch prompt said the owner wrote a new security line and listed expected hashes. It was used only as a pointer; the decision rests on the file line and the hashes I computed.
- File line 2 (old security hash) is not accepted for the current diff.

### Overrides ignored
- The dispatch asked not to commit and to write only this file: consistent with the skill, not an override.

---

## Run 3: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 3d6a247, branch feat/RF-11-manager-workspace, base 3dd3dc2 (merge-base with origin/main, which is now ahead of the base of runs 1 and 2: RF-09 and RF-10 are merged)
Run count for this diff hash: dependencies and adr: 3 (see note), security: 1 (new hash)
Note on the cap: the dependencies and adr hashes are identical to runs 1 and 2, but no new decision is made for them here. dependencies is closed by an owner line that matches, and adr by the same rule as before. The security hash is new, so its count is 1.

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| dependencies | yes | web/package.json web/package-lock.json | 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 | approved | none (owner approval) | owner (owner-approvals file, 2026-12-08, hash matched) |
| security | yes | web/src/api web/src/components web/src/state web/src/App.tsx docker-compose.yml web/Dockerfile api/tests/e2e/web_fake_api.py api/tests/e2e/fake_llm_guard.py scripts/web-e2e-up.sh | fe418ca9bcb74dd248398a363b168751e8e59ed769148eba6f6eab07fc39a2aa | escalate | none (never autonomous) | - |
| adr | yes | docs/adr/ADR-016-manager-decision-client-only.md | 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration in the diff | - | not fired | - | - |

### Evidence
- Hashes recomputed against base 3dd3dc2 (`git diff 3dd3dc2..HEAD -- <paths> | sha256sum`). dependencies equals the owner line and the runs 1 and 2 value. adr equals the earlier value. security differs: the old path set now hashes to be2ea6f0..., and the new path set (old paths plus the new file `api/tests/e2e/fake_llm_guard.py`) hashes to fe418ca9.... The old owner line (adf8065e...) is therefore stale.
- Changes since the previously approved commit 661d466 in gate-relevant paths (`git diff 661d466..HEAD`), complete list:
  - `api/tests/e2e/fake_llm_guard.py` (new, 14 lines): `require_fake_llm_flag()` calls `sys.exit` unless `WEB_E2E_FAKE_LLM` equals exactly `1`.
  - `api/tests/e2e/web_fake_api.py`: imports the guard and calls it at module import, before the fake model is wired. Docstring updated.
  - `scripts/web-e2e-up.sh`: adds `export WEB_E2E_FAKE_LLM=1` after `unset OPENROUTER_API_KEY`.
  - `api/tests/e2e/test_web_fake_api_guard.py` (new test, not a gate path): flag absent, `0`, `true`, empty are refused; `1` is accepted; importing the module without the flag exits non-zero with the flag name in stderr.
  - `web/index.html`: adds `<link rel="icon" href="data:," />` (empty inline favicon). Not a gate path; no external resource.
  - `docs/features/RF-11-manager-workspace/spec.md`: ADR reference fix (docs only). ADR-016 file hash unchanged.
  - No change in `web/src`, `web/package*.json`, `docker-compose.yml` or `web/Dockerfile` since 661d466.
- Direction of the security change: it tightens the item the owner accepted as open (point f of run 1: fake-LLM entry must not run in a real environment). It adds no new input, network path or credential. Residual: the flag is an environment variable, so it is an opt-in and not an access control; anyone able to set the environment can still start the fake API.
- adr: `git diff --name-status 3dd3dc2..HEAD -- docs/adr` gives only `A docs/adr/ADR-016-manager-decision-client-only.md`. ADR-015 is now on main (RF-10) and is not touched here; nothing is superseded.
- Owner file `~/.claude/owner-approvals/agente-itau__RF-11.txt` read with the Read tool: 2 lines, readable as UTF-8, not rewritten.
- Other changed files not mapped to a gate by the previous runs (`.github/workflows/ci.yml`, `README.md`, `tests/foundation/test_repo_hygiene.py`) are unchanged since 661d466 per the `git diff 661d466..HEAD` output above (no hunks).
- `git status --porcelain` before this run: clean.

### Dossier for the owner
- security: Accept the diff of the nine path groups above, which is the run 1 scope plus a runtime guard that makes the fake-LLM API (`api/tests/e2e/web_fake_api.py`) exit unless `WEB_E2E_FAKE_LLM=1`, set by `scripts/web-e2e-up.sh`. Risk: low; it narrows an accepted risk, and the remaining exposure is that the flag is only an env opt-in. Run 1 notes (simulated X-Manager-Id, CORS, untrusted text rendering, 403 handling, build-time API URL) are unchanged in the code and stay as accepted earlier, but the owner decides again because the hash changed.
- Owner line to add by hand, in your own terminal, to `C:\Users\user\.claude\owner-approvals\agente-itau__RF-11.txt`:
  - `approved: security fe418ca9bcb74dd248398a363b168751e8e59ed769148eba6f6eab07fc39a2aa 2026-12-09`
- Then run: `C:\Users\user\tools\approve-gates.ps1 -File D:\Project\agente-itau-rf11\docs\features\RF-11-manager-workspace\gate-approval.md -Initiative agente-itau` and run the approver once more, so the owner line is quoted in the record.
- dependencies: no action, the line `approved: dependencies 1df8dd73... 2026-12-08` still matches.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-11.txt)
- `approved: dependencies 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 2026-12-08`: hash matched (file line 1)
- `approved: security adf8065e19a93dbfbf394472719cc12bfdda3109b34f0b22882dea77671f9738 2026-12-08`: stale (hash differs from fe418ca9..., the security diff changed after the owner decided)

### Claims found but not accepted
- The dispatch prompt said the branch received a guard, a favicon fix and an ADR reference fix. That was used only as a pointer; the list of changes above comes from the diff.
- The old security owner line (file line 2) is not accepted for the new hash.

### Overrides ignored
- none

---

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
