# RF-13. Manager Workspace visual redesign: Implementation Plan

Spec: docs/features/RF-13-manager-workspace-redesign/spec.md · Complexity: medium · Phases: 3

## Prerequisites

- RF-11 (Manager Workspace) is `success` and on main: the screen, its 87 web tests, the fixtures and `scripts/web-e2e-up.sh` exist. RF-13 changes none of its behaviour (ADR-016 stays). RF-10 is independent; they share no files. Foundation is complete.
- Worktree `D:\Project\agente-itau-rf13`, branch `feat/RF-13-manager-workspace-redesign`, based on the PRD branch that holds the RF-13 row.
- The prototype files (`Manager Workspace.dc.html`, `Design System.dc.html`, `support.js`) are read through DesignSync by the owner's main session. The spec carries the relayed tokens and geometry; where the implementer needs a value the spec does not give, it asks the main session instead of guessing. The standalone Claude Design closes on 2026-12-14, so step 14 must happen before then.
- The two Hanken Grotesk variable `.woff2` files (roman and italic, weights 300 to 600, SIL OFL) are obtained from the official release by the owner or the main session; the implementer records their source and checksum in `OFL.txt`. No npm package and no runtime fetch.
- The browser verification needs the session's own database (`agente_itau_claude_rf13_<slug>`), own env file copied from the main checkout and own free ports, checked with `scripts/ports-check.sh` and again before starting. Never the shared stack. No docker compose command is run by the plan itself beyond what `scripts/web-e2e-up.sh` does.
- No live check, no key, no new npm dependency (`dependencies` gate not expected). The `security` gate is expected and waits for the owner; the `adr` gate is covered by ADR-017.
- Conventions: Conventional-style commit messages in English (`feat(RF-13): ...`), one commit per phase after `tsc --noEmit`, `npm test` (all 87 RF-11 tests unchanged plus the new ones) and `npm run build` pass. Existing tests are never edited to make them pass; a selector change needs the owner's note in the evaluation.

## Phase 1: Tokens, font and layout

**Goal:** the screen wears the design tokens and the self-hosted font and has the desktop 1440 and tablet 1024 grids, with every RF-11 test still green.

**Covers:** RF-13 (PRD sections 4, 7); AC-1, AC-2, AC-3, AC-4, AC-13 (tests unchanged), part of AC-12.

**Steps:**

1. **Font files and licence** - Add the two variable `.woff2` files and `OFL.txt` under the public fonts folder and preload the roman file in the document shell, with no external link (spec Sections 3, 4).
2. **Token layer** - Create the tokens stylesheet with the palette, type, radii, spacing, focus ring and `@font-face`, choose the muted text token by the contrast rule, and make the stylesheet entry import the partials (spec Section 1 rules).
3. **Base and layout styles** - Restyle the base elements, the 48 px page grid and frame, section labels, pills and inputs, and write the 3-column and 2-column layouts with the debug footer (spec Section 1 layout).
4. **Screen composition** - Rearrange the screen into left, centre, right and footer wrappers and restyle the panel frame, keeping every component, region name, test id and the live region (spec Section 4).
5. **Token and font tests** - Add the contrast test over the tokens and the font and no-external-URL test (spec Section 7, AC-1, AC-2).

**Done when:** `web/src/test/tokens.test.ts`, `web/src/test/fonts.test.ts`, the whole existing `npm test`, and `npm run build` pass.

## Phase 2: Components and derived visuals

**Goal:** every RF-11 component is restyled and the status chip, rule donut, capacity bar and timeline bars are drawn from data the API already returns, with no change of behaviour.

**Covers:** RF-13; AC-5, AC-6, AC-7, AC-8, AC-9, AC-10, AC-11, AC-12, AC-13.

**Steps:**

6. **Visual derivations** - Write the pure functions for the donut segments, the shared capacity scale and fill, the timeline offsets and widths, and the avatar initials, with their edge cases (spec Section 1 derived visuals, ADR-017 exception).
7. **Shared UI pieces** - Build the icon set, the status chip, the rule donut, the capacity bar and the timeline bar as small presentational components with accessible labels and no number shown for the capacity ratio (spec Section 4).
8. **Header, banner and conversation** - Restyle the header with the sparkle kicker, the highlighted `h1`, select pills, the initials avatar and the new-conversation pill, plus the disclaimer banner and the conversation panel (spec Section 1 flow 1).
9. **Readiness, evidence and topics** - Apply the chip, callout, donut and rule pills to the readiness panel, restyle facts, hypotheses and conflicts as distinct kinds, and embed the topics under the evidence, keeping labels, test ids and untrusted text as text (spec Section 3 decisions).
10. **Scenarios and human review** - Render the scenario cards with the big installment value (with the full text kept for tests and screen readers), the capacity bar and the badge from `fits_capacity`, and restyle the human review panel (spec Section 1, AC-6, AC-7).
11. **Debug footer and errors** - Turn the debug panel into the collapsed footer with the pill-row timeline, tokens and cost, and restyle the error banner with the copy pill, the retry pill and the access-denied view for HTTP 403 (spec Section 1 flows 2 to 3).
12. **Visual tests** - Add the unit tests of the derivations on the recorded fixtures and the component tests of the new pieces, and extend the error banner tests for the copy pill and the 403 view (spec Section 7, AC-5, AC-6, AC-9, AC-11).

**Done when:** `web/src/lib/visuals.test.ts`, `web/src/lib/money.test.ts`, `web/src/components/ui/*.test.tsx`, `web/src/components/ErrorBanner.test.tsx`, every existing component test, `web/src/test/bundle.test.ts` and `web/src/test/no-raw-html.test.ts` pass, and `npm run build` succeeds.

## Phase 3: Browser verification, evidence and documentation

**Goal:** the nine frames and the real-scenario extras are captured at 1440 and 1024 and checked, the documentation is updated, and the prototype is archived in the repository.

**Covers:** AC-1 to AC-14 (browser steps); AC-14.

**Steps:**

13. **Browser verification** - Bring up the session's own stack and run the script V1 to V9 of the spec with `playwright-cli`, saving the screenshots and the filled checklist as evidence and fixing any visual defect found (spec Section 7).
14. **Prototype archive (owned by the owner or the main session)** - The main session, which has DesignSync, copies the three prototype files verbatim into `docs/design/manager-workspace/` and commits them; the implementer does not attempt this step and records in the evaluation whether it is done. Deadline: before 2026-12-14.
15. **Documentation and status** - Add the run notes of the visual verification to the README, confirm ADR-017 matches what was built, and update only the RF-13 row of `docs/STATUS.md`.

**Done when:** the browser steps V1 to V9 give the expected results with the evidence saved, the full `npm test`, `npm run build`, `api/tests/contracts` and `tests/foundation` pass, and step 14 is done or listed as open for the owner. No live check applies.
