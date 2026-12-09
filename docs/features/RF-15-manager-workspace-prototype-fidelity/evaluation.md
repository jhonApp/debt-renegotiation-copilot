# Evaluation: RF-15 Manager Workspace prototype fidelity

## Cycle 1 of 4: needs human
Date: 2026-12-09
Commit evaluated: efa8aeb, branch feat/RF-15-manager-workspace-prototype-fidelity, base e22d76e
Judging: model-assisted (medium complexity, a gate fired)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Typecheck | pass | `npx tsc --noEmit` exit 0; `npm run build` (default env and with `VITE_API_BASE_URL=http://127.0.0.1:9`) built OK. No lint script exists in `web/package.json`. |
| Full web suite, default 5 s timeout | FAIL (timing) | `npx vitest run` on this commit, runs 1 and 2 of the whole suite: each 127/129 pass; failing `Header > rejects an invalid free manager id` and `HumanReviewPanel > registers a decision locally`, both "Test timed out in 5000ms". |
| Full web suite, `--testTimeout=30000` (diagnostic only) | pass | 32 files, all tests pass (129). Shows the logic is green; it is not the project command. |
| Named tests exist and ran | pass (note) | Every test named in spec section 7 was found and ran, except the `labels.test.ts` names: the spec lists `blocker titles by type`, `unknown values fall back to the raw text`, `conflict sources are mapped`, `fact value mapping for objectives`, `scenario name drops the suffix only when it equals term_months`, `maps every value set of the contracts`; the file holds 5 tests with other names (`maps objectives and falls back to the raw value`, `maps fields...`, `maps sources and conflict sources`, `maps rule names, results and blocker titles`, `cuts the term suffix only when it equals the term`) that cover the same behaviours. The ErrorBanner test is named `403 hides the panel grid and Nova conversa brings it back` (spec: `403 hides the panel grid`). Judged renamed, not missing. |
| Test diff against the base | pass | No deleted test, no new skip/xfail. Edits: DisclaimerBanner (wait for `error-banner` instead of "Enviar", disclaimer assertion unchanged; spec-listed), tokens (3 pairs added, none removed), ErrorBanner (one test added). `StatusChip.test.tsx` was not edited (spec expected an edit; the existing assertion still passes). |
| Architecture contracts | pass | No architecture-test config in the diff. |
| Component Overview | pass | Files of the spec table exist in the diff (styles, App, Header, Panel, every panel, labels, visuals, scripts/fidelity). |
| Live evidence | n/a | Spec: no live check. |

### Criteria
Harness (independent re-run, see below): 2265 pass, 72 allowed, 0 fail, 0 global fail; identical to the committed report. Only 14 of 16 get a mark because AC-3 and AC-6 map to tests that time out here.
- ✓ AC-1 harness exists, covers frames and widths, baseline stored (fidelity-map and fidelity-compare tests pass; V1, V2 re-run: 46 measurement files, 23 side-by-side images; the baseline report has 776 failing rows, so the failing path is exercised)
- ✓ AC-2 frame and grid (V3, rows F: 0 failing)
- — AC-3 header (rows H 0 failing; V4 wrap seen in the cabecalho-1024 image; but `Header.test.tsx::rejects an invalid free manager id` times out at 5 s, pre-existing on e22d76e; unknown until a run under normal load is green)
- ✓ AC-4 section labels (rows F-06 pass)
- ✓ AC-5 conversation (ConversationPanel.test passes; rows C 0 failing)
- — AC-6 human review (rows R 0 failing; `HumanReviewPanel.test.tsx::registers a decision locally` times out under full-suite load, 3.0 s alone on this commit vs 2.9 s on base; unknown until green under normal load)
- ✓ AC-7 readiness (visuals, StatusChip, RuleDonut, ReadinessPanel tests pass; rows D pass)
- ✓ AC-8 pending items and topics (labels, TopicsPanel tests)
- ✓ AC-9 facts, hypotheses, conflict (EvidencePanel and labels tests; V5)
- ✓ AC-10 scenarios (ScenariosPanel, CapacityBar, labels tests; rows S)
- ✓ AC-11 debug footer (DebugPanel test; rows G)
- ✓ AC-12 403 screen (ErrorBanner tests incl. the new one; X-01; the negado image shows no customer data, code and trace id with "copiar")
- ✓ AC-13 error banner, skeletons, spinner (rows X; frames erro, timeout, carregando)
- ✓ AC-14 raw codes (labels tests; global raw-code scan: no hit)
- ✓ AC-15 deliberate differences (tokens tests; harness: no orange text, banner present, A-06 disabled Enviar; every allow-list entry used has a reason, A-07 unused)
- ✓ AC-16 regression and scope (build passes; only web/src, scripts/fidelity, feature docs and STATUS changed; no package.json or lockfile change; no third-party request. Full `npm test` is not green at 5 s, see Findings 1 and 2)

### Application run
- Bring-up: archived prototype on 127.0.0.1:8124 (`python -m http.server`), product built with `VITE_API_BASE_URL=http://127.0.0.1:9` on `vite preview` 127.0.0.1:5176; 5174 never touched; session `rf15-verify`, headless Chromium; servers and session stopped afterwards.
- V1: `node scripts/fidelity/run.mjs all` with the output in an ignored scratch folder (the committed evidence was not overwritten): 23 prototype and 23 product frames measured, none missing.
- V2: 23 side-by-side images rebuilt; opened `ready-1440`, `negado-1440`, `cabecalho-1024-1024`: ok (prototype left, product right, same structure; the 403 title shows the real product copy, deliberate A-05).
- V3: 2265 pass / 72 allowed / 0 fail / 0 global fail; rows per group F35 H21 C9 R10 D20 E26 S18 G10 X20 = 169, equal to the committed report. Allow-list entries used: A-01, A-02, A-06, A-10, A-12, each with a reason.
- V4, V5: seen in the images (header wraps at 1024 and the document is not wider than the window; fact cards, hypothesis bubbles, evidence chips).
- V6, V7, V8: frames erro, timeout, carregando; global checks (raw code, orange text, horizontal scroll, third-party request) all pass; `npm run build` passes; `npm test` see above.
- Extra edge cases from the spec (very long free id, unknown values, null duration, reduced motion, blocked font) were not re-driven by me.

### Gates
- security: fired (web/src). Approved by the owner on 2026-12-09 per the approval record in the feature folder (Run 2). Recomputed `git diff e22d76e..HEAD -- web/src scripts/fidelity | sha256sum` = e2e4a64d35300e628a057a9a2418283e18bd8a3c386372a608daac0b5a915b5e, equal to the hash in the owner's line quoted there.
- schema, adr, dependencies, architecture-contract: not fired.

### Findings
1. `Header.test.tsx > rejects an invalid free manager id` times out at 5 s. Settled as pre-existing: on a clean checkout of main e22d76e (separate temporary worktree, own `npm ci`) it fails in the full suite (5258 ms) and in 1 of 3 isolated runs (5109 ms; 2935 ms in another). On this commit it passes in isolation at 3.9 s and 5.06 s and fails in both full runs (5140 ms). The test types 65+ characters with userEvent, so it sits at the 5 s edge on this slow host. Judged a borderline flaky pre-existing test, not a regression (2.9 vs 3.9 s is inside this host's noise). Fix hint: give the test an explicit timeout (not an assertion change).
2. `HumanReviewPanel.test.tsx > registers a decision locally` times out under whole-suite load on this commit in 2 of 2 full runs (5551 ms in run 2; 6032 ms in a loaded isolated run) but passes at 3.0 to 3.2 s alone (3 runs) and passes on base (3.7 s in the base full run with fewer files, 2.8 to 2.9 s alone). Judged load-sensitive; a small slowdown from the heavier DOM cannot be excluded, so CI timing decides.
3. Spec name drift (not blocking): six `labels.test.ts` tests and one `ErrorBanner.test.tsx` test are named differently from spec section 7; behaviour is covered.

### Soft-fails
- The project test command (`npm test`, 5 s per-test timeout) is red on this host for the two tests above in every full run; this blocks `success` here and only a normal-load run (CI) can settle it.
- No lint command exists for `web`.

### What I did not verify
- Pixel equality and browsers other than Chromium (out of scope per spec).
- Reduced-motion and blocked-font reloads, the one-scenario and capacity-zero cases in a browser (unit tests only).
- The CI result of a PR (no push, no PR here).

### Closing
Needs the owner or CI: the status closes with the sentence "marque o RF-15 como success com base no CI" after a green PR CI. If CI shows the HumanReviewPanel test red, run `implement-feature` on RF-15 again to look at the render cost.
