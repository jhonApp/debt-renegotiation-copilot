# RF-15. Manager Workspace prototype fidelity: Implementation Plan

Spec: docs/features/RF-15-manager-workspace-prototype-fidelity/spec.md · Complexity: medium · Phases: 4

## Prerequisites

- RF-13 (Manager Workspace visual redesign) is `success` and on main (2f12294 or later): the screen, its 116 web tests, the fixtures and the RF-13 evidence scripts exist. RF-11 and RF-09 are `success`. RF-14 runs in parallel and shares no files. Foundation is complete.
- Worktree and branch for the implementation are created by the owner or the orchestrator before the work starts (never the shared working tree); the feature branch is based on the branch that holds this spec.
- The prototype is archived in `docs/design/manager-workspace/` (byte-exact, sha256 in its README) and is read-only. The harness needs network for `unpkg.com` (React and Babel) and Google Fonts at run time; the product loads nothing from third parties.
- The harness needs no database, API, model, key or compose project. It needs own free ports (first free above 8123 for the prototype server and above 5173 for the product preview), checked with `scripts/ports-check.sh` and again right before starting, and the global `playwright-cli`. The owner's compose project is never touched.
- No live check, no new npm dependency (`dependencies` gate not expected). The `security` gate is expected and waits for the owner. No new ADR: a dated note is added to ADR-017.
- Conventions: Conventional-style commit messages in English (`feat(RF-15): ...`), one commit per phase after `tsc --noEmit`, `npm test` and `npm run build` pass. The existing tests are never edited to make them pass: only the three edits listed in spec section 7 are allowed, and any other selector change needs the owner's note.

## Phase 1: Comparison harness and baseline

**Goal:** the screen can be compared with the prototype by numbers, and the baseline report on main shows the gap as failing rows, before any fix.

**Covers:** RF-15 (PRD section 4); AC-1.

**Steps:**

1. **Correspondence map** - Write the map of rows (the E-xx ids of the spec's fidelity tables), the frames, the selectors for both sides, the tolerance kinds, the raw-code allow-list and the allow-list A-01 to A-14 with their reasons (spec Section 3, "Harness design").
2. **Measuring scripts** - Write the prototype measuring script (tabs, viewport buttons, conflict toggle) and the product measuring script (API answered from the fixtures through routes, the derived hypothesis and conflict stubs, the held reply, the timeout, the typed-message and tablet-header frames), both writing JSON per frame and width (spec Section 3, frames and driving).
3. **Comparator and images** - Write the comparator that applies the tolerances and the allow-list, scans for raw codes and writes the report, and the script that builds the side-by-side images (spec Section 3, comparator and report).
4. **Offline tests** - Add the map-shape and comparator unit tests so the tool is guarded in CI without a browser (spec Section 7, AC-1).
5. **Baseline run** - Run both renderers and the comparator on the unchanged product and store the measurements, the side-by-side images, the baseline report and the run notes in the evidence folder (spec Section 7, V1, V2).

**Done when:** `web/src/test/fidelity-map.test.ts`, `web/src/test/fidelity-compare.test.ts` and the whole existing `npm test` pass; the baseline report exists and lists the failing rows; harness steps V1 and V2 pass.

## Phase 2: Frame, header, conversation and review

**Goal:** the page frame, the section-label pattern, the header, the conversation and the human review match the prototype within the stated tolerances, with every existing test green.

**Covers:** RF-15; AC-2, AC-3, AC-4, AC-5, AC-6, part of AC-13 (spinner), part of AC-15.

**Steps:**

6. **Tokens, frame and layout** - Add the missing tokens, the taupe page, the card with the 48 px grid and radius 36, the `360 / fluid / 400` and `300 / fluid` grids, the panel padding and gaps, and the one section-label style used by every panel heading and sub-heading (spec Section 3, F-01 to F-07).
7. **Header** - Rebuild the header controls: kicker, the `h1` with a bar that no longer strikes the letters, the status line with dot and icon, the pill selects with the avatar inside, "+ Nova conversa", and the wrap at 1024 (spec Section 3, H-01 to H-12).
8. **Conversation and review** - Restyle the conversation (caption, bubble with the orange edge, "Não enviada", textarea, "Enviar", spinner) and the human review (sentence with the sparkle, option pills, the disabled "Nenhum" state, note, registered decisions), keeping the markup that the existing tests select (spec Section 3, C-01 to C-07, R-01 to R-05).

**Done when:** the existing `npm test` (including `web/src/components/Header.test.tsx`, `ConversationPanel.test.tsx`, `HumanReviewPanel.test.tsx` and `web/src/test/tokens.test.ts`) and `npm run build` pass; the harness report shows rows F-01 to F-07, H-01 to H-12, C-01 to C-07 and R-01 to R-05 passing or allowed.

## Phase 3: Readiness, evidence, topics and pt-BR copy

**Goal:** the readiness, evidence and topics panels match the prototype, and no raw code shows on screen.

**Covers:** RF-15; AC-7, AC-8, AC-9, AC-14, part of AC-15.

**Steps:**

9. **pt-BR mappings** - Write the pure mapping functions and the new copy for objectives, field keys, sources, conflict sources, rule names and result words, and blocker titles, with the raw-value fallback, and use them in the fact labels and values (spec Section 1 mapping table).
10. **Readiness** - Rebuild the top row with the donut beside the chip and the callout, the contiguous donut arcs, the chip with the status code and the hidden long text, the rule rows and the pending cards (spec Section 3, D-01 to D-08; Section 7, StatusChip edit).
11. **Evidence and topics** - Restyle the fact cards with the origin and confirmed pills and the "Corrigir" pill, the hypothesis bubbles with evidence chips, the conflict card with source cards, and the topic pill rows with the "Usar pergunta" chip, keeping the hidden "Fato" and "Conflito" texts and the badge text the tests select (spec Section 3, E-01 to E-08).

**Done when:** `web/src/lib/labels.test.ts`, `web/src/lib/visuals.test.ts`, `web/src/components/ui/StatusChip.test.tsx`, `RuleDonut.test.tsx`, `EvidencePanel.test.tsx`, `TopicsPanel.test.tsx`, `ReadinessPanel.test.tsx`, the whole `npm test` and `npm run build` pass; the harness report shows rows D-01 to D-08 and E-01 to E-08 passing or allowed and the raw-code scan with no hit.

## Phase 4: Scenarios, debug, 403, errors and final comparison

**Goal:** every row of the map passes or is allowed, the final report and the side-by-side images are stored, and nothing else changed.

**Covers:** RF-15; AC-10, AC-11, AC-12, AC-13, AC-15, AC-16.

**Steps:**

12. **Scenarios** - Restyle the scenario cards (name rule, months pill, price, the 24 px bar with the new capacity label, fit chip, totals, indicator note) and move the disclaimer pill to the end of the panel (spec Section 3, S-01 to S-09).
13. **Debug, errors and skeletons** - Restyle the debug footer (toggle label over the existing checkbox, grid rows, summary line), the error banner, the per-panel pulse skeletons and the spinner, and build the 403 view that replaces the panel grid, with the one test edit it needs (spec Section 3, G-01 to G-05, X-01 to X-04; Section 7, DisclaimerBanner edit).
14. **Final comparison and notes** - Run the harness on all frames at both widths, fix what the report still fails, store the final report, measurements and side-by-side images, append the dated note to ADR-017 and confirm the test list, the build and the absence of changes outside the scope (spec Section 7, V3 to V8; ADR-017 note).

**Done when:** `web/src/components/ErrorBanner.test.tsx`, `DisclaimerBanner.test.tsx`, `DebugPanel.test.tsx`, `ScenariosPanel.test.tsx`, `ui/CapacityBar.test.tsx`, the whole `npm test` (116 existing plus the new tests) and `npm run build` pass; harness steps V3 to V8 pass with zero unexplained failures and the final report lists every allow-list entry used.
