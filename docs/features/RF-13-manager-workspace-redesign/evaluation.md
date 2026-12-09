# Evaluation: RF-13 Manager Workspace visual redesign

## Cycle 1 of 4: needs human
Date: 2026-12-09
Commit evaluated: 95a8cd3, branch feat/RF-13-manager-workspace-redesign, base 9503ffb
Judging: model-assisted (medium complexity, a gate fired)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (typecheck, tests, build) | pass | `tsc --noEmit` exit 0; `npm test` 115 of 116 passed on the default 5 s timeout (1 timeout, Header.test "rejects an invalid free manager id", the known slow-machine flake); re-run with `--testTimeout=30000`: 116 of 116 passed; `npm run build` ok; `api/tests/contracts` 25 passed against a private MCP container; `tests/foundation/test_repo_hygiene.py` 9 passed. The web package has no lint script. |
| Foundation DB schema and stack smoke | not run (soft-fail) | Excluded by the owner for this run: they go through `docker compose exec` on the shared project. CI decides. |
| Named tests exist and ran | pass | Every test named in the spec (tokens, fonts, visuals, ui/*, ErrorBanner new tests, money) is present and ran in the 116. |
| Test diff against the base | pass | Only appends: ErrorBanner.test.tsx (+`within` import, 2 new tests), money.test.ts (1 new describe); the other new test files are additions. No deleted, loosened or skipped test. |
| Architecture contracts | pass | No architecture-test config in the diff. |
| Component Overview | pass with a note | All new files exist. Panel, ConversationPanel, HumanReviewPanel, DisclaimerBanner and TopicsPanel have no TSX diff (restyled through the CSS partials, verified in the browser). `docs/design/manager-workspace/*` is absent: plan step 14, owned by the owner/main session. |
| Out-of-scope paths | pass | `git diff --name-only` has nothing under api/, mcp-server/, db/, docker-compose.yml, .github/; package.json and package-lock.json untouched. |
| Live evidence | n/a | The spec has no live check. |

### Criteria
- ✓ AC-1 tokens and contrast (tokens.test 4 tests; browser: values as relayed, muted #5a524b, min 5.00:1 over every visible text node in 11 frames at 1440 and 1024, no orange text, focus ring 3 px blue, blue only on sparkle and focus)
- ✓ AC-2 self-hosted font (fonts.test; browser: request origins are only localhost web and API, both woff2 200, Hanken Grotesk normal and italic loaded; no http URL in added lines)
- ✓ AC-3 desktop 1440 (grid 360px 584px 400px, debug footer 1392 wide, topics inside the centre block; document width = window)
- ✓ AC-4 tablet 1024 (grid 300px 652px, scenarios 976 wide on the row below, no horizontal scroll)
- ✓ AC-5 chip and donut (unit and component tests; browser: READY chip with check, "5/5", aria-label "5 de 5 regras aprovadas...", R1..R5 pills with word and code; NOT_READY 4/5; UNSUPPORTED no donut)
- ✓ AC-6 capacity bar (unit tests; browser: scale 1980 gives fill 83.3333% and 49.2424%, mark 60.6061%; bar is aria-hidden with empty text; "não cabe"/"cabe" from fits_capacity at the JSX; ADR-007 exception recorded in ADR-017)
- ✓ AC-7 scenarios (ScenariosPanel.test existing; browser: "R$ 1.650,00" kept as text, disclaimer inside the panel, no numbers without SUCCESS)
- ✓ AC-8 evidence and topics (existing tests unchanged; browser: FATO, CONFLITO and BLOQUEANTE tags, topics inside the centre block)
- ✓ AC-9 debug footer (visuals and TimelineBars tests; browser: collapsed by default, 19 real events, llm.call bar tl-llm, all others tl-other, duration, tokens "376", cost "-")
- ✓ AC-10 header and identity (initials test; browser: kicker, h1 44 px 300, avatar "AS", seeded names, disclaimer and POC label in every frame)
- ✓ AC-11 errors (ErrorBanner tests; browser: network banner with API URL and retry, 60 s timeout copy via fake clock (no real 60 s wait), 403 view with RF-11 copy, "copiar", no retry, no data panels)
- ✓ AC-12 accessibility (browser: 3 px rgb(43,63,255) outline on every control reached by Tab, Enter sends, polite live region "Resultado: READY...", no animation under reduced motion, fonts blocked gives the fallback stack with no overflow)
- ✓ AC-13 behaviour unchanged (RF-11 tests unedited; contracts 25 passed; only seeded names, R1..R5, real event names, 60 s copy, blocking income conflict; console errors only the induced ones: abort, 403, timeout)
- ✓ AC-14 nine frames plus extras (re-captured by the verifier at both widths: vazio, carregando, READY, NOT_READY, UNSUPPORTED, erro de API, tempo esgotado, acesso negado, depuração, conflito de renda, saldo desatualizado)

### Application run
- Own resources: database agente_itau_claude_rf13_verify (migrations without ALTER ROLE lines, seed), MCP container rf13-verify-mcp on 8096, fake-LLM API on 8016, vite preview on 5189 built with VITE_API_BASE_URL on 8016. All removed afterwards, ports verified closed.
- V1 to V9 re-run with playwright-cli headless at 1440 x 900 and 1024 x 768: ok (see Criteria). Screenshots kept only in the verifier's scratch folder, not in the repository.
- Extra check by the evaluator: font files blocked (no overflow, fallback in use); reduced motion (0 running animations); gate hash recomputed.
- Not replayed in the browser: capacity equal to zero, durations null, very long customer name (covered by unit tests only).

### Gates
- security: fired; approved by the owner's typed line (`approved: security 64f5125e... 2026-12-09`, in the owner's approvals file for RF-13), quoted in gate-approval.md. I recomputed `git diff 9503ffb..HEAD -- web/src web/index.html web/public/fonts | sha256sum` = 64f5125e6bb4799c8bc2d0aaf9d8eda0135bfdf36c25e7fa5f0cff41fa131b5b, equal to the recorded hash.
- adr: fired (ADR-017 only, one line changed, supersedes nothing); approved by rule in gate-approval.md; hash 45442ca1... recomputed and equal.
- dependencies, schema, architecture-contract: not fired.

### Findings
1. Plan step 14 open: `docs/design/manager-workspace/` does not exist. The plan's "Done when" accepts it as "done or listed as open for the owner", so it does not fail the feature, but it is a Component Overview item and has a deadline (2026-12-14, when the standalone Claude Design closes). Closed by the owner or the main session (DesignSync).
2. Foundation DB schema test and stack smoke were not run here by instruction; CI must decide them (the implementer's run of the schema test failed without a diagnosis).
3. The default vitest timeout of 5 s is exceeded intermittently on this machine (Header.test); not a code defect, passes at 30 s.
4. Stale line in the STATUS section ("gate-approver and verify-feature not run yet") replaced by this evaluation. It was never an approval.

### Soft-fails
- tests/foundation/test_db_schema.py and the stack smoke: not run (shared docker compose project off limits).
- Plan step 14 file copy: not done (belongs to another session).

### What I did not verify
- Pixel equality with the prototype (the prototype files are not in the repository; checklist of the spec's geometry only).
- Owner review of new inferred copy (kicker, callouts, rule descriptors, "copiar") and of the inferred values (muted token, ERROR chip, timeline colours).
- Chromium only; no mobile, no dark theme.
- Upstream checksum of the font files and byte-identity of OFL.txt (no download).
- Behaviour with a real model (not needed by the spec).
