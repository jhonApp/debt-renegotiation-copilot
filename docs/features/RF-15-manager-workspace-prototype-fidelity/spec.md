# RF-15. Manager Workspace prototype fidelity: Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split in the PRD) · Complexity: medium (web only, about 20 files plus a measuring harness; no API, data or dependency change; classified medium because of the number of components, the copy mappings and the numeric browser verification) · Status: Draft · Date: 2026-12-09

Mode: single feature, no interview. The owner confirmed the recommended defaults in chat ("confirmo") for every point below, including every item marked `(inferred)`, and in particular: the 403 screen replaces the panel grid; the scenario label suffix is cut only when it equals `term_months`; the "FATO" badge becomes visually hidden text; the harness comes first, in 4 phases. The visual source of truth is the archived prototype in `docs/design/manager-workspace/` (`Manager Workspace.dc.html`, `Design System.dc.html`, `support.js`, byte-exact, sha256 in its README). Unlike RF-13, this spec writer read the prototype file itself: every "prototype" value below was taken from its inline styles. The measured gap is `docs/design/manager-workspace/fidelity-gap.md` (2026-12-09, main at 2f12294).

## 1. Technical Overview

**What.** The RF-13 screen (`web/`) is brought to the component shape of the prototype: the page frame (taupe page, white 48 px-grid card), header controls, status line, conversation bubble, review options, readiness chip, donut, rule rows, pending items, fact cards, hypotheses, conflict card, topics, scenario cards with the capacity bar, disclaimers, debug footer, 403 screen, loading skeletons and error banner. The raw codes the API returns (`REDUCE_INSTALLMENT`, `balance:ctr-001`, `MISSING_FIELD`, `(PASS)`...) are shown as pt-BR copy. Fidelity is proven by numbers: a headless-browser harness renders the prototype and the product in the same state, reads computed style and bounding boxes of corresponding elements, and compares them within stated tolerances, with an explicit allow-list of the deliberate differences.

**Why.** RF-13 was verified 14/14 but the product is far from the prototype in component shape (fidelity-gap.md). Root cause: the RF-13 spec was written without the prototype file (subagents cannot use DesignSync), from a summary of tokens, radii and column widths, and its verification was "by checklist, no pixel diff". That proved conformity to a checklist, not fidelity. The prototype is now in the repository, so the spec can quote its exact values and the verification can be numeric.

**Scope.**

**Included:**
- Core feature: the component-by-component table of section 3 (prototype value, product value today, target), the CSS and markup changes that reach it, the pt-BR mappings, and the harness (map, two measuring scripts, comparator, side-by-side images, report).
- Cross-cutting: the disclaimer "Valores fictícios, não são ofertas" stays visible in every state (security T11; RF-11 AC-1) and now also appears in the debug footer; facts, hypotheses and conflicts stay distinct by text and shape (RF-11 AC-4); untrusted text stays text (RF-11 AC-12, `web/src/test/no-raw-html.test.ts`); money stays integer cents (ADR-007) with the ADR-017 geometry-only exception.
- Input contracts (Consumes, from RF-13, RF-11 and RF-09): `DecisionResponse` (`readiness.status`, `readiness.rules[{rule_id, result}]`, `readiness.blockers` and `pending_blockers` `[{rule_id, field, type, resolution}]`, `investigation_topics`, `evidence.facts[{field, value, source, confirmed}]`, `evidence.hypotheses[{statement, evidence_refs}]`, `evidence.conflicts[{field, sources, blocking}]`, `simulation.scenarios[{label, term_months, installment_cents, charges_cents, total_cents, fits_capacity}]`, `simulation.monthly_capacity_cents`), `ApiError` (`kind`, `status`, `code`, `traceId`), `DebugRun.events`, `/healthz`. No new field is requested from the API.
- Output contracts (Provides): none. No later feature consumes the screen. The harness and its map are a reusable tool (`scripts/fidelity/`), not a contract.

**Deferred:** none from the PRD row. Left for later if the owner asks: a pixel-diff run in CI, a mobile layout, a dark theme (PRD section 6).

**Excluded:** any change to `api/**`, `mcp-server/**`, `db/**`, contracts, readiness or simulation rules, request handling, the reducer's behaviour, the storage keys, the 60 s timeout, `docker-compose.yml`, CI, and any npm dependency (no new package). ADR-016 stays (manager decision client-only). ADR-017 stays (one dated note is appended, section 3). The prototype's "Reproduzir demonstração" button and `demo()` are not built. Sample data of the prototype (names, figures, texts) is never used as data or copy.

**Requirements / Business Rules.**
- Source of truth for layout, sizes, type, colour, states and inline styles: `Manager Workspace.dc.html`. Where `Design System.dc.html` differs, the main file wins and the difference is listed (the only one found: the NOT_READY chip has a 2 px graphite border in the design system file and none in the main file; target = main file, white fill, no border `(inferred)`).
- Deliberate differences stay (ADR-017, RF-11): orange is never text (a graphite word on an orange bar or fill); the muted text token stays `#5A524B` (the prototype `#6B635B` is about 3.9:1 on off-white); the dark top banner with the disclaimer and "Autenticação simulada (POC)"; names, scenario labels and amounts come from the API; the real 60 s timeout copy and the real 403 copy; "Enviar" is disabled while the message is empty; "Nenhum" is the default review option and "Registrar" is enabled with it (RF-11 behaviour). Section 3 ends with the allow-list that the harness reads.
- Visuals only from data the API already returns. The new rule: the capacity label "capacidade R$ 1.200,00" shows `simulation.monthly_capacity_cents` formatted by `formatCents`: a figure from the API, with no arithmetic. The bar geometry stays the ADR-017 exception.
- Raw codes shown as pt-BR (the value sets were checked in `api/app/contracts/common.py` (`Objective`, `RuleResult`), `web/src/api/types.ts` (`BlockerType`, `Resolution`) and the fixtures; unknown values fall back to the raw text, never an error):

| Raw value | Where it appears | Shown as |
|---|---|---|
| `REDUCE_INSTALLMENT` / `PAY_OFF_FASTER` (fact value of `renegotiation_objective`) | fact card | "reduzir parcela" / "quitar mais rápido" |
| `conditions_version` | fact label | "Versão das condições" `(inferred)` |
| `balance:<contract_id>` | fact label and conflict title | "Saldo do contrato <contract_id>" |
| `balance` (no id) | blocker field | "Saldo" `(inferred)` |
| `contract_id` | fact label | "Contrato" `(inferred)` |
| `monthly_payment_capacity`, `declared_monthly_income`, `renegotiation_objective` | fact label (already mapped) | unchanged |
| fact `source` `conversation` / `mcp` | origin pill | "conversa" / "mcp" |
| conflict source `conversation:msg-1` / `mcp` | source card | "conversa · msg-1" / "mcp" |
| rule `PASS` / `BLOCK` / `SKIPPED` | rule row | "aprovada" / "falhou" / "não avaliada"; the code in parentheses is no longer shown |
| rule ids R1..R5 | rule row name | "Contrato identificado", "Saldo atualizado", "Condições consultadas", "Objetivo confirmado", "Capacidade confirmada" (the prototype names; they match the meanings in `mcp-server/internal/readiness/types.go` comments; R5 is shorter than the RF-13 descriptor, which wrapped) |
| blocker `type` `MISSING_FIELD` / `STALE_DATA` / `CONTRADICTION` / `UNKNOWN` | pending card title | "Dado ausente" / "Dado desatualizado" / "Dado divergente" / "Pendência" `(inferred, no grammatical gender to compose)` |
| blocker `resolution` | pending card action line | existing copy ("perguntar ao cliente", "o sistema consulta de novo na próxima mensagem", "revisão humana") |
| readiness `status` in the chip | chip | the code itself (`READY`, `NOT_READY`, `UNSUPPORTED`, `ERROR`) as the prototype does; the long phrase stays as visually hidden text and the italic callout carries "pronto para simular" etc. |
| blocker or error `detail` / server `message` | nowhere | never shown (unchanged) |

Event names in the debug footer (`llm.call`, `mcp.call`...) and trace ids are real identifiers, shown as received (the prototype also shows event names and a trace id in monospace).

**Requirements / UX Flows.** Identical to RF-11 flows 1 to 8 and RF-13 flows. Only presentation changes, plus these behaviour-neutral items:
1. The conversation caption "Gerente · msg-N" (N = position of the message in the conversation, `(inferred)`); "Não enviada" appears under the last message when `state.error` exists, is not an access error, and that message has no run.
2. The 403 view replaces the panel grid (section 3, F-403). The header, the top banner and the debug footer stay. "Nova conversa" or a change of manager or customer clears it (the reducer already does).
3. The debug toggle is a pill-like button row "▸ DEPURAÇÃO desligada" built on the existing checkbox (section 4).

**Error Handling.** No new failure path. The cases and their visuals are those of RF-13 section 1 with the shapes of section 3 (error banner, 403 view). Missing or invalid visual input (empty `rules`, `monthly_capacity_cents` not positive, null durations, unparsable `ts`) degrades as in RF-13 (donut or bar omitted); with no bar there is no capacity label either. A harness failure (a renderer does not load, a selector is not found) is reported as a failed row, never skipped silently.

## 2. Architecture Impact

**Affected components:** `web/index.html` (no change expected); `web/src/styles.css` and `web/src/styles/*.css`; `web/src/App.tsx`; every component in `web/src/components/*.tsx`; `web/src/components/ui/*` (new icons, chip, donut arcs, capacity label, skeleton); `web/src/copy/pt-BR.ts`; `web/src/lib/fields.ts`, `web/src/lib/labels.ts` (new); `web/src/lib/visuals.ts` (one new pure function); `web/src/test/*` (new and edited tests, section 7); `scripts/fidelity/*` (new); `docs/features/RF-15-manager-workspace-prototype-fidelity/*`; `docs/adr/ADR-017-*.md` (dated note); `docs/STATUS.md` (RF-15 row only). Nothing under `api/`, `mcp-server/`, `db/`, `docker-compose.yml`, `.github/` or `docs/design/manager-workspace/` (read-only archive).

```mermaid
flowchart LR
    Proto["Prototype: docs/design/manager-workspace, served over HTTP"] --> MeasureP["scripts/fidelity/measure-prototype.js"]
    Product["Product: web build with vite preview"] --> MeasureW["scripts/fidelity/measure-product.js"]
    Fixtures["web/src/test/fixtures plus derived stubs"] -->|"page.route answers"| Product
    Map["scripts/fidelity/fidelity-map.json"] --> MeasureP
    Map --> MeasureW
    MeasureP --> Json["evidence/measurements/*.json"]
    MeasureW --> Json
    Json --> Compare["scripts/fidelity/compare.mjs"]
    Allow["allow-list in fidelity-map.json"] --> Compare
    Compare --> Report["evidence/report.md and report.json"]
    Json --> Sbs["evidence/side-by-side/*.png"]
```

**Patterns followed (observed):**
- Plain CSS with custom properties, partials imported by `web/src/styles.css`, no UI kit (ADR-017; `web/src/styles/tokens.css`, `base.css`, `layout.css`, `components.css`).
- Small presentational components, text as React text nodes, no `dangerouslySetInnerHTML` (`web/src/test/no-raw-html.test.ts`); all user-facing text in `web/src/copy/pt-BR.ts`; inline SVG icons that are `aria-hidden` (`web/src/components/ui/Icon.tsx`).
- Tests select by text, role, label, `data-testid`, `data-kind`, `data-resolution` and the classes `status-error`, `status-retry`, `slowest`, `access-denied`; vitest runs with `css: false`, so tests do not see styles (`web/vite.config.ts`).
- Fixtures recorded from the real stack and validated by Python (`web/src/test/fixtures/*.json`, `api/tests/contracts/test_web_fixtures.py`).
- Browser verification with `playwright-cli` headless and `run-code --filename` scripts, evidence next to the feature (`docs/features/RF-13-manager-workspace-redesign/evidence/script-*.js`, `measurements-*.json`).
- Money as integer cents in one utility (`web/src/lib/money.ts`).

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Verification | Numeric comparison: two measuring passes (prototype, product) write JSON, a Node comparator applies map, tolerances and allow-list | Pixel diff; one script driving both pages; checklist | No new package; the comparator is testable offline; two passes need the same frame names in both; text-dependent sizes need relaxed tolerances |
| Where it runs | Headless `playwright-cli` by the implementer and the verifier, each with own ports; not in CI | Run in CI | The prototype loads React and Babel from `unpkg.com` (`support.js` lines 1143 to 1147) and CI has no network; vendoring them would change the archived bytes and sha256, so it is not done |
| What runs in CI | Offline vitest tests only: map shape, comparator logic on synthetic measurements, copy mappings | Nothing; a visual test | Guards the tool and the mappings against rot, costs nothing, proves no fidelity by itself |
| Product data in the harness | `page.route` answers `/healthz`, `POST /messages` and `/debug/*` from the repository fixtures; no API, no database, no model, no compose | Real stack with the fake LLM (`scripts/web-e2e-up.sh`) | No shared resource is touched and no database name is needed; the real-stack path was proven by RF-11 and RF-13 and no behaviour changes |
| Hypotheses and conflict frames | The script derives stubs at run time from `scenario1_ready`, adding only schema fields (hypotheses, one conflict); no new fixture file | New fixture file in `web/src/test/fixtures` | The Python fixture test is untouched; the stub is not a recorded payload (said in the report) |
| Frame geometry | Product card `width: min(100%, 1440px)`, product viewport 1440 and 1024; prototype viewport 1600 and 1100 (its page has `min-width: 1100px`); every box is measured relative to the card | Same viewport for both | Card-relative numbers are comparable; the sticky top banner sits outside the card and outside the measurement |
| Tolerances | Typography and colour exact; sizes explicit in the prototype within 1 px; text-dependent sizes within 8%; vertical position by order and sibling gaps only | Looser or pixel | Copy differs from the prototype, so absolute y cannot match |
| 403 screen | Replaces the panel grid like the prototype, keeps real copy, the error code and the trace id with "copiar" | Keep the empty panels under a banner (RF-13) | RF-11 "403 with no data" is met more strongly; the conversation panel (and "Enviar") disappears, so one test waits for something else (section 7) |
| Test-compatible markup | Keep the text, label or role the tests select, restyled or visually hidden (section 7 table) | Edit the tests | Zero weakened assertions; a few `sr-only` duplicates |
| Donut | One `<circle>` per rule drawn contiguous by result (PASS, BLOCK, SKIPPED), ring 16 px, no gaps, via a new pure function; `donutSegments` and its tests unchanged | Aggregate to two arcs | Matches the prototype's two-tone conic ring and keeps the 4-circle component test |
| ADR | No new ADR. A dated note is appended to ADR-017: verification is now numeric; the capacity label shows an API figure with no arithmetic | New ADR | The exception is not widened, nothing is superseded; autonomous under the owner's `adr` rule |

**Assumptions** (every inference is `(inferred)`; the owner confirmed all of them in chat):
- Owner-confirmed decisions: web only; ADR-016 and ADR-017 stay; the deliberate differences stay; the prototype demo button is not built; visuals only from API data; new chrome copy and pt-BR mappings allowed and listed; verification numeric; the 116 RF-11 and RF-13 web tests stay green and are edited only where the selected markup changes; the 403 screen follows the prototype; the scenario label suffix is cut only when equal to `term_months`; the "FATO" badge becomes visually hidden text; harness first in 4 phases.
- `(inferred)` items: the phase order; the folder `scripts/fidelity/` for the tool and `evidence/` for outputs; all tolerances and the pill-radius equivalence rule; prototype viewports 1600 and 1100 and the product card `min(100%, 1440px)`; stubs derived at run time and a blocking conflict in the stub; `page.clock` for the timeout frame with a real 60 s wait as fallback; no vendoring of React and Babel; the offline vitest tests; the caption "Gerente · msg-N"; the "Não enviada" rule; the blocker titles; the labels "Versão das condições", "Saldo", "Contrato"; the conflict title "Conflito de <field label in lower case>"; the code-and-trace pill and "copiar" in the 403 view; the contiguous donut; the scenario label cut; the rule names (prototype names); the new SVG icons; the label and bar disappearing together; the placeholder "O que o cliente disse?"; the extra frames "digitando" and "conflito"; the folder name.
- The NOT_READY chip follows the main prototype file (no border); the design system file differs.
- The prototype glyphs (`✓ ✕ ✦ ⚠ ⇄ ⧉ ⊘ ⓘ ↗ ▾ ▸`) are drawn as inline SVG icons in the product (consistent with RF-13); only the icon box size is compared.
- Scenario labels from the API read "Cenario A - 12 meses" (no accent, fixture `scenario1_ready.json`); the visible card name is "Cenario A" uppercase when the suffix `- N meses` equals `term_months`, otherwise the label as received; the full label stays as visually hidden text.
- The seeded names are shorter than the prototype's ("Gerente Exemplo Um" without " · mgr-001"; the option text is fixed by `Header.test.tsx`); widths that depend on them are text-dependent.

**PRD traceability.**

| PRD block | Part of the spec |
|---|---|
| Section 4, RF-15 row: component-by-component fidelity (page frame, header controls, conversation bubble, review options, status chip and donut, rule rows, fact cards, scenario cards and capacity bar, pending items and topics, section headings, debug footer, 403 screen) | Section 3 fidelity tables; AC-2 to AC-13 |
| Section 4: raw codes and enums shown as pt-BR copy | Section 1 mapping table; AC-14 |
| Section 4: verification renders prototype and product and compares measured geometry, type and colour within tolerances | Section 3 harness; AC-1, AC-15 |
| Section 4: no change to API, contracts, rules or behaviour; deliberate differences kept; tests green, edited only where markup changes | Section 1 Excluded; section 7 test table; AC-15, AC-16 |
| Section 5 (wave 6, depends on RF-13, parallel with RF-14) | Prerequisites of the plan |
| Section 6 (out of scope: dark theme, brand assets, new screens, API change) | Section 1 Excluded |
| ADR-007, ADR-016, ADR-017, DP-01, security T11 | Section 1 rules; AC-15 |

### Harness design

**Files.** `scripts/fidelity/fidelity-map.json` (correspondence, tolerances, allow-list), `scripts/fidelity/measure-prototype.js` and `scripts/fidelity/measure-product.js` (each a `playwright-cli run-code --filename=...` script of the form `async page => {...}`), `scripts/fidelity/compare.mjs` (Node ESM, no dependency), `scripts/fidelity/side-by-side.js` (a `run-code` script that loads two screenshots in an HTML page and captures them left and right). Outputs in `docs/features/RF-15-manager-workspace-prototype-fidelity/evidence/`: `measurements/<side>-<frame>-<width>.json`, `side-by-side/<frame>-<width>.png` (prototype left, product right), `baseline-report.md` and `baseline-report.json` (run in phase 1, before any fix), `report.md` and `report.json` (final), plus the run notes `NOTES.md`.

**Correspondence declaration.** Each row of `fidelity-map.json`: `id` (E-xx, the ids of the tables below), `frames` (list), `prototype` and `product` (each `{css, text?, nth?}`; the prototype has no classes, so it uses `aria-label` sections, tag, text and position), `props` (list of property checks), `tolerance` kind per property, `allow` (list of allow-list ids that excuse a property). The product side gets stable hooks only where a CSS selector would be fragile: `data-fid="E-xx"` attributes are NOT added to the product; selectors use roles, test ids and classes that exist.

**Properties measured** (via `getComputedStyle` and `getBoundingClientRect`, relative to the card): `fontSize`, `fontWeight`, `fontStyle`, `letterSpacing`, `lineHeight`, `color`, `backgroundColor`, `borderTopWidth`, `borderTopColor`, `borderBottomWidth`, `borderBottomColor`, `borderRadius` (four corners), `paddingTop/Right/Bottom/Left`, `gap`, `height`, `width`, `gridTemplateColumns`, `display`, `flexDirection`, plus `x`, `y` for order and sibling gaps.

**Tolerance kinds.**

| Kind | Rule |
|---|---|
| `exact` | Equal after normalising to computed values (font size in px, weight, style, RGB colour, border width) |
| `ls` | `letterSpacing` within 0.05 px |
| `fixed` | Prototype declares the size in px (48, 56, 104, 32, 24...): within 1 px |
| `grid` | Grid column tracks, padding and gaps: each within 1 px |
| `radius` | Equal within 1 px, or both at least half the element height (a pill) |
| `text` | Width or height that depends on the text: within 8% |
| `order` | Only the vertical order and the gap between consecutive siblings (within 1 px); absolute y is not compared |
| `present` | The element exists and is visible |

**Frames.** Each frame is captured at 1440 and at 1024 (18 captures for the nine tabs) plus extras: (1) `vazio`; (2) `carregando`; (3) `ready` (the product answers `scenario1_ready` plus the stub hypotheses, so fact cards, hypotheses, scenarios and debug are comparable); (4) `notready` (`scenario2_missing_capacity`); (5) `unsupported` (`scenario5_unsupported`); (6) `erro` (`error_internal`, HTTP 500; the prototype shows HTTP 502, copy differs); (7) `timeout` (reply held 60 s; `page.clock.runFor(60000)` if available, else a real wait); (8) `negado` (`scenario7_forbidden`); (9) `debug` (toggle on after `ready`, answered by `debug_run`, `debug_runs`, `debug_metrics`); extras: `conflito` (prototype toggle "Conflito de renda" on READY; product stub with one blocking conflict `declared_monthly_income`, sources `conversation:msg-1` and `mcp`), `digitando` (a message typed in both, so the enabled orange "Enviar" is compared), `cabecalho-1024` (header wrap at 1024 with the longest seeded names selected). The stub for `ready` adds two hypotheses, `["msg-1"]` and `["msg-1", "doc-002"]`, built from `scenario1_ready` at run time; it adds no field outside the `DecisionResponse` schema.

**Driving the prototype.** Serve `docs/design/manager-workspace` with `python -m http.server <port> --bind 127.0.0.1` (own port); open `Manager Workspace.dc.html`; click the tab buttons named `1 · Vazio` to `9 · Depuração`, `Desktop 1440`, `Tablet 1024` and `Conflito de renda: desligado`; wait until React and Babel have rendered (network needed). **Driving the product:** `npm run build` then `vite preview` on an own port with `VITE_API_BASE_URL` pointing to an unused local origin that `page.route` intercepts (answering `OPTIONS` with 204 and CORS headers, `POST /messages` with the fixture body and status and the trace id header, `/healthz` with `health_ok`, `/debug/*` with the debug fixtures); fill the textarea, click "Enviar"; browser storage cleared between frames.

**Comparator and report.** `compare.mjs` reads the map, the two measurement sets and the allow-list; for each row, frame and property it writes pass, fail, or allowed (with the allow-list id). The report lists every failure with prototype value, product value and tolerance, the count per component, the allow-list entries actually used, and the frames and rows not found. Exit code non-zero when any row fails without an allow-list entry. The report also scans the visible text of every product frame for raw codes (regex `\b[A-Z]+_[A-Z_]+\b`, `balance:`, `conditions_version`, `\((PASS|BLOCK|SKIPPED)\)`) and fails on any hit outside the raw-code allow-list (the chip statuses `READY`, `NOT_READY`, `UNSUPPORTED`, `ERROR`, the 403 error code pill, trace ids and debug event names).

**Allow-list** (data in `fidelity-map.json`, each entry with a reason; a row may be excused only by an entry that names it):

| ID | Difference | Reason | Excuses |
|---|---|---|---|
| A-01 | Last word of the `h1` and of the 403 title is graphite on an orange bar, not orange text | Orange is never text (ADR-017) | `color` of the word; `background` of the bar is checked separately |
| A-02 | Muted text `#5A524B` instead of `#6B635B` | 4.5:1 contrast (ADR-017, RF-13 AC-1) | `color` of every muted element |
| A-03 | Dark top banner with the disclaimer and "Autenticação simulada (POC)" | RF-11 AC-1, ADR-008 | not part of the card; no row |
| A-04 | Names, labels, amounts, event names, trace ids and every text from the API or the product copy | Data comes from the API; the prototype sample data is never copied | text content; widths and heights marked `text` |
| A-05 | Timeout copy (60 s), 403 copy, error copy by `error_code` | Real copy (RF-11, RF-13) | text content |
| A-06 | "Enviar" and "Registrar" disabled colours while empty or without a run, and "Registrar" enabled with "Nenhum" | RF-11 behaviour | `backgroundColor`, `opacity` of those buttons in the frames where they are disabled |
| A-07 | Inline SVG icons instead of Unicode glyphs | Consistent drawing; the glyph box is compared, not the glyph | glyph `fontSize` |
| A-08 | Review options list the real scenarios plus "Nenhum"; with no scenario only "Nenhum" (disabled) | RF-11 (`HumanReviewPanel.test.tsx`) | number of option rows |
| A-09 | Composer label reads "Mensagem" (prototype "Mensagem do gerente") | `getByLabelText("Mensagem")` is exact in RF-11 tests | text |
| A-10 | Topic row radius 28 when it holds a second line (description and question); action chip reads "Usar pergunta" | Topics carry title, description and question (RF-11); the button is tested | `borderRadius` of the row when two lines; chip text |
| A-11 | Conflict source cards show no value, and no "não bloqueante" note; "bloqueante" tag when `blocking` is true | The API gives no value per source; RF-13 keeps the blocking tag | children of the conflict card |
| A-12 | Debug rows hold step, status, error and data as a second 12 px line; no "Total" sum line | RF-13 AC-9 (data as text); nothing is summed | row height (`text`); summary line |
| A-13 | Orange pulse skeleton opacity range and timing as prototype (no difference); `prefers-reduced-motion` turns it off | Accessibility | not excused: compared |
| A-14 | Page behind the screen is taupe only outside the card; the sticky banner sits above the card | RF-11 AC-1 | y of the card top when the banner is present: measured from the card |

(A-13 is listed so the reviewer sees that the skeleton animation is compared, not excused.)

#### Fidelity tables (prototype value, product value today, target)

Values are computed px at 1440 unless said. "P" is `Manager Workspace.dc.html`; "now" is the product on main at 2f12294 (CSS in `web/src/styles/*.css`). Every row is a row of `fidelity-map.json`; the tolerance kind is in the last column.

**Page frame, grid, panel and section label**

| ID | Element | Prototype (P) | Now | Target | Kind |
|---|---|---|---|---|---|
| F-01 | Page behind the card | `body` background `#8A7B70`, margin 0, font Hanken Grotesk, colour `#2B2A28` | `html` taupe; `body` white full width | `body` taupe (`--c-taupe`); the sticky top banner full width above the card | exact |
| F-02 | Card | `width` 1440 (1024 tablet), background white plus two 48 px grid gradients `rgba(43,42,40,.045)`, radius 36, padding `32 40 24`, column flex gap 24 | none (`.app` max 1600, padding `0 24 40`) | `.frame`: `width: min(100%, 1440px)`, same background, radius 36, padding `32 40 24`, flex column gap 24, centred | fixed, radius, grid |
| F-03 | Main grid | `grid-template-columns` `360 / minmax(0,1fr) / 400` = `360 552 400`, gap 24, `align-items: start`; tablet `300 / minmax(0,1fr)` = `300 620`, scenarios `grid-column 1 / -1` | `360 584 400` / `300 652` | `360 552 400` at 1440; `300 620` at 1024 (follows from the card padding 40); breakpoint stays 1200 | grid |
| F-04 | Column stack | flex column gap 24, `min-width: 0` | same | unchanged | grid |
| F-05 | Panel | background `#EEE9E1`, radius 32, padding 24, column flex, gap 16 (Conversa, Revisão humana) or 20 (Prontidão, Contexto, Cenários) | padding `28 28 24`, block layout, h2 margin-bottom 16 | `.panel` padding 24 and flex column with those gaps; the centre block (evidence and topics) one panel with gap 20 | grid, radius |
| F-06 | Section label (every sub-heading) | row: flex, align centre, gap 12; text 11 px, weight 400, `letter-spacing .2em` (2.2 px), uppercase, colour `#6B635B` (A-02); then a flex-1 line height 1 px, `#8C8279`, opacity .4 | h2 weight 600, solid `#8C8279` line; Regras, Pendências, Fatos, Hipóteses, Conflitos and "Decisões registradas" are bold h3 14 px | one `.section-label` style for the panel h2 and every h3 sub-heading (Regras, Pendências, Fatos, Hipóteses, Conflitos, "Tópicos de investigação", "Decisões registradas"), weight 400, line opacity .4; the headings stay headings | exact, ls |
| F-07 | Body text | 15 px / 1.5, graphite | 15 px / 1.45 | 15 px; line-height 1.5 where the prototype says 1.5 (bubble, textarea, empty texts, hypothesis), 1.45 elsewhere (as P) | exact |

**Header (page frame level)**

| ID | Element | P | Now | Target | Kind |
|---|---|---|---|---|---|
| H-01 | Header | flex wrap, gap 20, `justify-content: space-between`, `align-items: flex-end` | flex wrap, gap `16 32`, centred | as P; at 1024 the controls wrap under the title block as in P (frame `cabecalho-1024`) | grid, order |
| H-02 | Title block | column, gap 10 | block | column, gap 10 | grid |
| H-03 | Kicker | row gap 10: sparkle 22 px blue + 11 px label weight 400, `.2em`, uppercase, muted | sparkle 18, gap 8, label weight 600 | sparkle 22, gap 10, weight 400 | exact, fixed |
| H-04 | `h1` | 44 px, weight 300, `letter-spacing -.02em` (-0.88 px), `line-height 1`, margin 0 | 44 px, 300, -0.44 px, line-height 1.1 | letter-spacing `-.02em`, line-height 1; last word graphite over an orange bar that must not read as a strike: the bar is a background behind the glyph box from the baseline area, not a line across the letters: `linear-gradient` from 62% to 100% of the line box, text never crossed (A-01) | exact, ls |
| H-05 | Status line | `role=status`, row gap 8, 14 px: dot 10 px (orange when the API is up, graphite when down), icon 13 px weight 600 (check or cross), text 14 px graphite | one 13 px muted line, no dot | dot 10 px, icon (SVG, A-07) and text 14 px from `useHealth` (`ok` shows orange dot and check; `api_down` and `db_down` graphite dot and cross); text unchanged | exact, fixed |
| H-06 | Control group | flex wrap, gap 12, centre | flex wrap, gap `12 16`, end | gap 12, centre; the "+ Nova conversa" button `align-self: flex-end` | grid |
| H-07 | Field label | column, gap 4; 11 px, `.16em`, uppercase, muted, weight 400 | 12 px, normal | 11 px, `.16em`, uppercase | exact, ls |
| H-08 | Manager select pill | wrapper `#EEE9E1`, radius 999, padding `0 14`, height 48, gap 8; native select `appearance:none`, 15 px, height 44, `min-width 150`, then a chevron | white select, 1 px graphite border, min-height 48 | the wrapper is the pill (off-white, no border) around a native select with `appearance: none`, height 44, `min-width: 150px`, plus an SVG chevron; label tied by `htmlFor`/`id` | fixed, radius, exact |
| H-09 | Customer pill | wrapper as H-08 with padding `0 14 0 4`, gap 10; avatar inside; name `min-width 150` | select white, avatar outside | pill wrapper with the avatar and the native select inside; same `htmlFor`/`id` | fixed |
| H-10 | Avatar | 40 px circle, border 3 px orange, white, 13 px weight 600, `box-sizing: border-box` | 52 px, 4 px box-shadow ring, 16 px | 40 px, 3 px border, 13 px/600; initials unchanged (`initials()`) | fixed, exact |
| H-11 | "+ Nova conversa" | transparent, border 2 px graphite, radius 999, height 48, padding `0 22`, 15 px weight 500; hover graphite fill and white text | min-height 48, border 1 px | border 2 px, height 48, padding `0 22`, 15/500, same hover; the "+" is an icon | fixed, exact |
| H-12 | Free-manager row ("Outro") | none | exists (RF-11) | restyled with the same pill tokens; no prototype row to compare | present |

**Conversation**

| ID | Element | P | Now | Target | Kind |
|---|---|---|---|---|---|
| C-01 | Caption | 12 px muted, "Gerente · msg-1" | none ("Você:" inside the bubble) | caption 12 px "Gerente · msg-N" above the bubble; the bubble holds only the text | exact |
| C-02 | Bubble | white, radius `24 24 24 6`, `border-bottom 3px solid #FF6A13`, padding `14 18`, 15/1.5 | white, radius 24, no edge, padding `10 16` | as P | radius, grid |
| C-03 | "Não enviada" | 13 px weight 600 with a warning icon, under the bubble when the send failed | none | shown by the rule in section 1 | exact |
| C-04 | Outcome line | none | 13 px muted line | kept, 13 px muted, under the bubble (RF-13 live-region copy) | present |
| C-05 | Textarea | `rows 3`, no resize, border 1.5 px `#8C8279`, white, radius 24, padding `14 18`, 15/1.5, placeholder "O que o cliente disse?" | 1 px graphite border | as P (placeholder is new chrome copy) | exact, radius |
| C-06 | Counter and "Enviar" row | counter 13 px muted; "Enviar" orange, graphite text, height 48, padding `0 26`, 15 px/600, radius 999, gap 10 | counter 12 px; button min-height 40, weight 500, 1 px border | counter 13 px; button height 48, padding `0 26`, 15/600, no border; disabled while empty (A-06); the `digitando` frame compares the enabled state | fixed, exact |
| C-07 | Spinner | 16 px, border 2.5 px graphite, top transparent, `.9s` | 12 px, 2 px, .8 s | 16 px, 2.5 px, .9 s; label "Enviando" unchanged | fixed |

**Human review**

| ID | Element | P | Now | Target | Kind |
|---|---|---|---|---|---|
| R-01 | Decision sentence | row gap 12: blue sparkle 18 px + text 15 px / 1.45 weight 500 | 12 px muted | 15/1.45/500 with the sparkle; text `DECISION_LABEL` unchanged | exact |
| R-02 | Options | column gap 8; each label a pill: white (selected) or `rgba(255,255,255,.55)`, height 48, padding `0 16`, gap 12, radius 999, 15 px; radio 18 px, `accent-color #FF6A13`; whole fieldset opacity .55 while there is no scenario | bordered fieldset with legend, native radios | the fieldset is borderless; the legend is visually hidden; pills as P; with no scenario only the "Nenhum" pill, disabled, opacity .55, and the line "Disponível quando houver cenários de simulação" (13 px muted) replaces `noScenarioChoice` copy (A-08) | fixed, exact |
| R-03 | Note | label 12 px muted; textarea border 1.5 px `#8C8279`, radius 20, padding `12 16`, 15 px, rows 2, no resize; counter right 12 px | 1 px graphite, radius 24 | as P | exact, radius |
| R-04 | "Registrar decisão do gerente" | height 48, padding `0 22`, 15/600, radius 999, orange (light grey when disabled) | min-height 40, 500 | as P (A-06 for the enabled state with "Nenhum") | fixed, exact |
| R-05 | Registered decisions | sub-heading (F-06); empty "Nenhuma decisão registrada." 15 px; card white, radius 20, padding `12 16`, 14/1.45, `b` 600 with a check, note, time 12 px muted + "apenas nesta tela" | 14 px card radius 24 | card as P; the text of RF-11 (`DECISION_LABEL`, chosen label, "Nenhum cenário escolhido") stays; "apenas nesta tela" is new chrome copy | radius, exact |

**Readiness**

| ID | Element | P | Now | Target | Kind |
|---|---|---|---|---|---|
| D-01 | Top row | flex wrap gap 24 centred: donut then a column (gap 10) with chip and callout | chip and callout stacked; donut beside the rules | donut beside the chip and callout as P; donut drawn only when RF-13 draws it (no rules or UNSUPPORTED: no donut, chip and callout only) | grid |
| D-02 | Donut | 104 px circle, ring thickness 16 (hole 72 px, background off-white), two tones; centre `n` 28 px weight 300 italic, line-height 1, `/N` 14 px | 104 px SVG, stroke 14, 1.2% gaps, centre 22 px | 104 px, ring 16 px, no gaps, contiguous by result (PASS orange, BLOCK graphite, SKIPPED light grey), centre `n` 28/300 italic and `/N` 14 px; `role="img"` and `aria-label` unchanged | fixed, exact |
| D-03 | Chip | inline-flex gap 10, radius 999, padding `0 26 0 12`, height 56, 24 px weight 600, `letter-spacing .04em`, graphite text; READY orange, NOT_READY white, UNSUPPORTED `#D9D6D2`; inner disc 34 px white, icon 18 px | min-height 56, 17 px, 12 px code | 24/600/.04em; disc 34 px white; the text is the status code; the long phrase and `(code)` form stay as visually hidden text (section 7); ERROR chip (no prototype) keeps RF-13 graphite fill with white text `(inferred)` | fixed, exact, ls |
| D-04 | Callout | 26 px italic weight 300 graphite | 26 px | unchanged | exact |
| D-05 | Referral notice (UNSUPPORTED) | white, radius 24, padding `18 20`, 15/1.5, bold first sentence | `.notice` | as P for geometry; text unchanged | radius, grid |
| D-06 | Rules list | `ul` column gap 8; row white, radius 999, padding `6 18 6 6`, gap 12, 15 px; disc 32 px (PASS orange with check, BLOCK graphite with white cross, SKIPPED light grey with dash), weight 700; id `b` 600 width 28; name flex 1; result 13 px muted | gap 6; descriptor 12 px muted; result with `(PASS)` | gap 8; id, name (mapped, section 1) and result word at 15 / 15 / 13 px; no code in parentheses | fixed, exact |
| D-07 | Pending items | sub-heading; card white, radius 24, padding `14 18`, flex gap 12, 15/1.45; disc 28 px orange with "!" weight 700; text: bold "R2 · Saldo desatualizado", line break, detail | bullet list with `MISSING_FIELD, R5` grouped by resolution | card per blocker (merged list as today): bold "<rule id> · <type title>" and a second line "<field label> · <resolution copy>"; grouping `data-resolution` markup stays on a wrapper | radius, grid |
| D-08 | Empty pending | "Nenhuma pendência." 15 px | `.empty` italic muted | 15 px graphite regular | exact |

**Context and evidence**

| ID | Element | P | Now | Target | Kind |
|---|---|---|---|---|---|
| E-01 | Fact grid | `repeat(auto-fit, minmax(240px, 1fr))`, gap 12 → 2 columns of 246 px | one column of 528 px | same rule (2 columns at 1440; at 1024 the centre is 620 wide, so 2 columns of 304) | grid |
| E-02 | Fact card | white, radius 24, padding `16 18`, column gap 10 | white, radius 8, 1.5 px graphite border, "FATO" badge | as P; the "Fato" text stays as visually hidden text inside the card (`getAllByText("Fato")` in RF-11); `data-kind="fact"` stays | radius, grid |
| E-03 | Fact label and value | label 13 px muted, line-height 1.3; value italic weight 300, `letter-spacing -.01em`, line-height 1.15, 30 px for money and numbers and 24 px for text | label and value inline, regular weight | as P; money goes through `formatFactValue`, objective and other mapped values 24 px | exact, ls |
| E-04 | Fact pills | row wrap gap 6: origin pill `#EEE9E1`, padding `4 12`, 12/500, radius 999; confirmed pill orange with check ("confirmado") or `#D9D6D2` with warning ("não confirmado"); "Corrigir" `margin-left: auto`, outlined 1.5 px graphite, height 32, padding `0 14`, 13/500, hover graphite fill | "Fonte: conversation · confirmado" meta line; "Corrigir" underlined link 15 px | pills as P (origin mapped, section 1); the "Fonte:" line is removed (the origin pill carries it); "Corrigir" stays a button (`getAllByRole("button", {name: /Corrigir/})`) | fixed, exact |
| E-05 | Hypothesis | white, radius `28 28 28 8`, `border-bottom 3px solid #FF6A13`, padding `16 20`, column gap 12; badge `#D9D6D2` radius 999 padding `4 12` 12/600 with a warning icon; text 15/1.5; row "Evidências" (12 px muted) with chips white, border 1 px `#D9D6D2`, bottom border 2.5 px orange, radius 999, padding `3 12`, 13 px monospace | radius 24, 5 px orange edge, "Hipótese (não confirmada)" tag, refs as grey meta | as P; the badge text stays "Hipótese (não confirmada)" (tested); refs as chips; "Corrigir" kept as a pill at the end of the evidence row; `data-kind="hypothesis"` stays | radius, fixed |
| E-06 | Conflict | card white, radius 24, border 2 px graphite, padding `16 20`, gap 10; title row 16/600 with an orange 28 px disc (swap icon): "Conflito de <field>"; two source cards (grid `1fr 1fr`, gap 10): `#EEE9E1`, radius 18, padding `12 14`, label 12 px muted; note 13 px | 3 px double graphite border, square corners, tags | as P (A-11): title `<span>Conflito</span> de <lower-case field label>` (the span keeps `getByText("Conflito")`), source cards from `sources[]` mapped, the "bloqueante" tag (kept, tested) after the title; `data-kind="conflict"` stays | radius, grid |
| E-07 | Empty lines | "Nenhum conflito.", "Nenhum tópico pendente." 15 px | italic muted | 15 px graphite regular; the product's own texts stay (A-04) | exact |
| E-08 | Topic row | white row, radius 999, padding `8 8 8 18`, gap 10, 15 px; blue sparkle, text flex 1 `min-width 180`, action chip orange, graphite, radius 999, padding `6 14`, 13/600 | white card with title, description, question and an outlined button | row as P holding sparkle, the title as `h3` (15 px, weight 400, line-height 1.45) and the button "Usar pergunta" as the orange chip; description and question as a 13 px second line (A-10); sub-heading F-06 | radius, fixed |

**Scenarios**

| ID | Element | P | Now | Target | Kind |
|---|---|---|---|---|---|
| S-01 | List | grid `repeat(auto-fit, minmax(300px, 1fr))`, gap 16 | column list gap 8 | as P (1 column of 352 px at 1440; at 1024 the panel spans the full row, so 2 columns) | grid |
| S-02 | Card | white, radius 28, padding `20 22`, column gap 14 | radius 24, padding `20 24`, grid | as P | radius, grid |
| S-03 | Header | row space-between: name 13/600, `.14em`, uppercase; months pill `#EEE9E1`, padding `4 12`, 13/500 | `h3` "Cenario A - 12 meses" plus "Prazo: 12 meses" | name = label without the suffix `- N meses` when N equals `term_months` (otherwise the label as received), `aria-hidden`, plus the full label and "Prazo: N meses" as visually hidden text (`getByText(s.label)` and `/Prazo: \d+ meses/` keep matching); pill "N meses" (`copy.scenarios.months`) | exact, radius |
| S-04 | Price | label "Parcela mensal" 12 px muted above; row baseline gap 8: "R$" 18 px weight 300, value 60 px weight 300 italic, `-.03em`, line-height 1 | "Parcela" beside the price | as P; `formatCentsParts`; the visually hidden full "Parcela: R$ n,nn" stays (three `R$ n,nn` elements per card, RF-13 test) | exact, ls |
| S-05 | Capacity bar | track height 24 radius 999 `#D9D6D2`; fill orange; mark `top -4 bottom -4`, width 3, graphite, radius 2; under it a 16 px row with the label "capacidade R$ 1.200,00" 12 px muted centred on the mark; bar sits under the price | height 14, mark 24 px, no label, bar under "Encargos/Total" | height 24, mark `top -4 bottom -4`; the label is a new component next to `CapacityBar`: "capacidade" + `R$` and the number in two separate spans (so the three-`R$ n,nn`-elements test holds), drawn only when the bar is drawn; fill and mark percentages unchanged (ADR-017); `CapacityBar` itself still renders no text | fixed, exact |
| S-06 | Fit chip | `align-self: flex-start`, inline-flex gap 6, radius 999, padding `6 14`, 14/600; orange with check when it fits, `#D9D6D2` with cross when not | outlined 12 px badges, no colour difference | as P; text from `fits_capacity` only | exact, radius |
| S-07 | Totals | `dl` grid `1fr auto`, gap `6 12`, 15 px, `border-top 1px #D9D6D2`, padding-top 12; `dt` muted "Encargos", "Total" with `dd` weight 600 | "Encargos: R$" and "Total: R$" spans above the bar | as P: `dt`/`dd` pairs ("R$ n,nn" in each `dd`) | exact, grid |
| S-08 | Indicator note | row gap 10: blue sparkle + 14/1.45 text | `.meta` 13 px | as P; text `indicatorNote` unchanged | exact |
| S-09 | Disclaimer | outlined pill at the bottom of the panel: border 1.5 px graphite, radius 999, padding `8 16`, 13/600, info icon, `align-self: flex-start` | white block at the top, 15 px | the pill moves to the end of the panel with the same text `DISCLAIMER` (still inside the scenarios panel, RF-13 test) | exact, radius |

**Debug footer**

| ID | Element | P | Now | Target | Kind |
|---|---|---|---|---|---|
| G-01 | Footer | `#EEE9E1`, radius 32, padding `16 24`, column gap 16, below the grid | `.panel` padding `28 28 24` | as P; always visible, collapsed by default | radius, grid |
| G-02 | Toggle row | row wrap space-between gap 12: toggle button (transparent, no border, padding `6 4`, 11 px, `.2em`, uppercase, graphite, arrow 14 px, state text 13 px muted `letter-spacing 0`, no uppercase: "desligada" / "ligada"); right: disclaimer 13 px weight 600 with an info icon | label with a checkbox and a sentence | the existing checkbox stays in the DOM, visually hidden, `aria-label="Depuração"` (so `getByLabelText("Depuração")` and `toBeChecked` hold); a visible label draws the arrow, "DEPURAÇÃO" and the state text; focus ring on the label via `:focus-within`; the panel h2 is visually hidden; the disclaimer text appears at the right | exact, fixed |
| G-03 | Header row | grid `200px 1fr 80px 120px 90px`, gap 12, 11 px, `.14em`, uppercase, muted, padding `0 16`; labels Evento, Linha do tempo, Duração (right), Tokens (right), Custo (right) | table, 9 columns | grid as P with the same labels (`copy.debug.columns`) | grid, exact |
| G-04 | Event row | same grid, white, radius 999, padding `8 16`, 14 px; name monospace 13 px; track height 14 radius 999 `#D9D6D2`; bar orange for model calls, graphite otherwise; duration, tokens, cost right aligned | table rows; track 12 px | grid rows keep `data-testid="event-row"` and the classes `status-error`, `status-retry`, `slowest`; track 14; second 12 px line with step, status, error and data (A-12); the tabs "Linha do tempo", "Execuções", "Métricas" and their tables keep working | grid, fixed |
| G-05 | Summary line | 13 px: Total, tokens, cost, trace id, colour legend | none | one 13 px line with the trace id and the legend "laranja = chamada ao modelo, grafite = ferramenta" (new chrome copy); nothing is summed (A-12) | exact |

**403, error banner, skeleton**

| ID | Element | P | Now | Target | Kind |
|---|---|---|---|---|---|
| X-01 | 403 view | in place of the grid: `section role=alert`, `#EEE9E1`, radius 36, padding `72 32`, column centred gap 18; "403" 120 px weight 300 italic, `-.04em`, line-height 1; title 34 px weight 300 with the last word orange; paragraph 17/1.5 max-width 460; pill white, radius 999, padding `8 16`, 13 px with a forbidden icon, "NOT_AUTHORIZED · trc-…" | graphite banner with a light-grey 403 and the other panels empty | the same section replaces the grid (conversation, review, readiness, evidence, topics, scenarios are not rendered); keeps `data-testid="error-banner"`, class `access-denied` and `role="alert"`; title is the real copy (`ERROR_COPY`), last word graphite over the orange bar (A-01); the pill shows `ApiError.code` and the trace id (as `error.traceId`) with a "copiar" pill beside it; no retry; header, banner and debug footer stay | exact, fixed |
| X-02 | Error banner | graphite, white text, radius 28, padding `18 24`, flex wrap gap 16 space-between; disc 40 px orange "!" 700 20 px; title 17 px weight 500; message 14 px `#D9D6D2`; "id de rastreio <id>" copy pill transparent border 1.5 px `#D9D6D2`, height 44, padding `0 16`, 14 px (id monospace 600); "Tentar novamente" orange height 44, padding `0 22`, 15/600 | radius 24, padding `16 24` | as P; copy by `error_code` and the API URL line for network errors stay; the retry button only where RF-13 allows | radius, fixed |
| X-03 | Skeletons | `#D9D6D2`, `mwPulse` opacity .55 to 1, 1.4 s ease-in-out infinite; readiness: bars 64 px × 60% then four 20 px × 90, 80, 85, 70%, all radius 999, gap 14; evidence: 2×2 grid of 110 px radius 24 (gap 12) and a 72 px radius 24; scenarios: two 300 px radius 28 | one 64 px shimmer block | per-panel skeleton shapes as P (a `skeleton` prop of `Panel`), `aria-busy` and the sr-only "Carregando..." stay; opacity pulse replaces the shimmer; `prefers-reduced-motion` stops it | fixed, exact |
| X-04 | Idle texts | 15/1.5 | `.empty` italic muted | 15/1.5 graphite regular; the product's text stays (A-04) | exact |

#### Behaviour-neutral note on focus

Every interactive element keeps the 3 px blue focus ring (RF-13 AC-12). The prototype uses `outline: 3px solid #2B3FFF; outline-offset: 2px` on most controls (orange or white ring on the dark error banner: product keeps blue outside, orange inside the banner buttons as P `(inferred)`).

## 4. Component Overview

**Frontend (`web/`).**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `web/src/styles/tokens.css` | Modified | Tokens | Add the tokens the tables need (radii 18, 20, 28, 36, spacing, `--c-taupe` use); `--c-muted` stays `#5A524B` |
| `web/src/styles/base.css` | Modified | Base | Taupe body, card background grid, one `.section-label` style, buttons (height 48, 2 px outline), inputs (1.5 px `#8C8279`), skeleton pulse, spinner 16 px |
| `web/src/styles/layout.css` | Modified | Layout | `.frame`, grid `360 / fluid / 400` and `300 / fluid`, panel gaps, header wrap |
| `web/src/styles/components.css` | Modified | Components | Every component shape of section 3 |
| `web/src/App.tsx` | Modified | Screen | `.frame` wrapper below the sticky banner; the 403 view replaces the grid; debug footer stays |
| `web/src/components/Header.tsx` | Modified | Identity | Kicker, `h1` bar, status line with dot and icon, pill selects with `htmlFor`/`id`, avatar inside the customer pill, "+ Nova conversa" |
| `web/src/components/Panel.tsx` | Modified | Panel frame | Section-label heading, `skeleton` prop, gaps; keeps `aria-labelledby`, `aria-busy`, `data-testid` |
| `web/src/components/ConversationPanel.tsx` | Modified | Conversation | Caption, bubble, "Não enviada", textarea and "Enviar" shapes |
| `web/src/components/HumanReviewPanel.tsx` | Modified | Decision | Sentence with sparkle, option pills, disabled "Nenhum" state, note, registered cards |
| `web/src/components/ReadinessPanel.tsx` | Modified | Readiness | Top row with donut, chip and callout; rule rows with mapped names and result words; pending cards |
| `web/src/components/EvidencePanel.tsx` | Modified | Evidence | Fact cards, hypothesis bubbles, conflict card, sub-headings; hidden "Fato" and "Conflito" texts |
| `web/src/components/TopicsPanel.tsx` | Modified | Topics | Pill rows with the "Usar pergunta" chip |
| `web/src/components/ScenariosPanel.tsx` | Modified | Scenarios | Card header, price, bar and label, chip, `dl` totals, indicator note, disclaimer pill at the end |
| `web/src/components/DebugPanel.tsx` | Modified | Debug | Footer shape, toggle label, grid rows, summary line |
| `web/src/components/ErrorBanner.tsx` | Modified | Errors | Banner shape; the 403 view (section 3, X-01) |
| `web/src/components/DisclaimerBanner.tsx` | Modified | Disclaimer | Restyle only (the dark banner stays); the footer disclaimer reuses its text |
| `web/src/components/ui/Icon.tsx` | Modified | Icons | New names: info, swap, copy, forbidden, chevron-down, chevron-right, warning |
| `web/src/components/ui/StatusChip.tsx` | Modified | Status chip | 24 px chip with the code and hidden long text |
| `web/src/components/ui/RuleDonut.tsx` | Modified | Donut | Contiguous arcs, ring 16, centre `n` and `/N` |
| `web/src/components/ui/CapacityBar.tsx` | Modified | Bar | Height 24 and the mark; still no text |
| `web/src/components/ui/CapacityLabel.tsx` | New | Capacity label | "capacidade" plus the formatted `monthly_capacity_cents` in split spans, positioned at the mark |
| `web/src/components/ui/TimelineBars.tsx` | Modified | Timeline bar | Track 14 px; colours unchanged |
| `web/src/lib/labels.ts` | New | Mappings | Pure functions: objective, source, conflict source, blocker title, field label for `conditions_version`, `balance`, `balance:<id>`, `contract_id`; raw fallback |
| `web/src/lib/fields.ts` | Modified | Field helpers | `fieldLabel` and `formatFactValue` call `labels.ts`; money handling unchanged |
| `web/src/lib/visuals.ts` | Modified | Derivations | One new pure function for the contiguous donut arcs; existing functions and tests untouched |
| `web/src/copy/pt-BR.ts` | Modified | Copy | New chrome strings (caption "Gerente", "Não enviada", placeholder, "apenas nesta tela", "id de rastreio", legend, rule names, result words, blocker titles, mappings); existing keys kept unless a table above replaces their use |

**Harness and tests.**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `scripts/fidelity/fidelity-map.json` | New | Correspondence | Rows E-xx, frames, selectors, tolerances, the allow-list A-01..A-14 with reasons |
| `scripts/fidelity/measure-prototype.js` | New | Measuring (prototype) | Drives the tabs and toggles, reads computed style and boxes, writes JSON |
| `scripts/fidelity/measure-product.js` | New | Measuring (product) | Routes the API from fixtures and stubs, drives the same frames, writes JSON |
| `scripts/fidelity/side-by-side.js` | New | Images | Builds side-by-side PNGs (prototype left) |
| `scripts/fidelity/compare.mjs` | New | Comparator | Applies tolerances and allow-list, writes `report.md` and `report.json`, scans raw codes |
| `web/src/test/fidelity-map.test.ts` | New | Unit (offline) | Map shape: every row has selectors for both sides, a known tolerance kind and frames; every allow-list id has a reason and is referenced |
| `web/src/test/fidelity-compare.test.ts` | New | Unit (offline) | Tolerance rules on synthetic measurements: exact, `ls`, `fixed`, `radius` pill rule, `text`, allow-list, missing element |
| `web/src/lib/labels.test.ts` | New | Unit | Every mapping of the section 1 table, unknown fallbacks, on values taken from the fixtures |
| `web/src/lib/visuals.test.ts` | Modified | Unit | Add the contiguous arcs; existing tests unchanged |
| `web/src/components/ui/RuleDonut.test.tsx`, `CapacityBar.test.tsx` | Unchanged | | must keep passing |
| `web/src/test/tokens.test.ts` | Modified | Contrast | Add the new text and background pairs; no existing check is loosened |
| `web/src/components/ui/StatusChip.test.tsx` | Modified | Component | Two assertions that include `(${status})` become the plain code (see the test table) |
| `web/src/components/DisclaimerBanner.test.tsx` | Modified | Component | The wait after the 403 changes (see the test table) |
| `docs/features/RF-15-manager-workspace-prototype-fidelity/evidence/*` | New | Evidence | Measurements, side-by-side images, baseline and final reports, notes |
| `docs/adr/ADR-017-design-tokens-plain-css-self-hosted-font.md` | Modified | ADR note | Dated note at the end, nothing else changed |
| `docs/STATUS.md` | Modified | Status | RF-15 row only |

## 5. API Contracts

RF-15 exposes no endpoint and changes none. It consumes the RF-09 contracts through `web/src/api/types.ts` exactly as they are (fields listed in section 1). The harness answers the same paths from fixtures with the status and trace id header recorded in each fixture file. No new request, header or field.

```json
{
  "evidence": {
    "facts": [{ "field": "balance:ctr-001", "value": 1800000, "source": "mcp", "confirmed": true }],
    "hypotheses": [{ "statement": "texto da hipótese", "evidence_refs": ["msg-1", "doc-002"] }],
    "conflicts": [{ "field": "declared_monthly_income", "sources": ["conversation:msg-1", "mcp"], "blocking": true }]
  }
}
```

(Shape of the stub the harness derives; values illustrative. The recorded fixtures are the data of record.)

## 6. Data Model

Not applicable: no storage, schema or migration. `localStorage` and `sessionStorage` keep exactly what RF-11 AC-15 allows; the harness writes only files under `docs/features/RF-15-manager-workspace-prototype-fidelity/evidence/`.

## 7. Testing Strategy

The PRD has no per-feature criteria block for RF-15; the criteria derive from the PRD section 4 row, the owner decisions and the fidelity gap (the same approach as RF-09, RF-11, RF-13). Unit and component tests run with `npm test`. "Harness" is the numeric comparison of section 3, run with `playwright-cli` headless. Total: 16 criteria. "Fake" means fixtures and routes; there is no live check.

| ID | Criterion | Proof | Tests |
|---|---|---|---|
| AC-1 | Harness: the map, the two measuring scripts, the comparator and the side-by-side script exist; a run covers the 9 tabs at 1440 and 1024 plus the extras `conflito`, `digitando`, `cabecalho-1024`, writes measurements, side-by-side images (prototype left) and `report.md`/`report.json`, and exits non-zero when a row fails outside the allow-list; the baseline run on main is stored | fake + harness | `web/src/test/fidelity-map.test.ts::every row has both selectors, frames and a tolerance kind`, `::every allow-list entry has a reason and is used`; `web/src/test/fidelity-compare.test.ts::applies each tolerance kind`, `::reports a missing element as a failure`, `::an allow-list entry excuses only the properties it names`; harness V1, V2 |
| AC-2 | Page frame and grid: rows F-01 to F-05 pass (taupe page, card 1440/1024 with radius 36, padding `32 40 24`, 48 px grid, columns `360 552 400` and `300 620`, panel padding 24 and gaps) | harness | harness V3 (frames `vazio`, `ready`, 1440 and 1024) |
| AC-3 | Header and status line: rows H-01 to H-12 pass, including the orange bar on the `h1` that no longer reads as a strike, the wrap at 1024, the pill selects with the avatar inside and the dot and icon status line | fake + harness | `web/src/components/Header.test.tsx` (existing, unchanged); harness V3, V4 (`cabecalho-1024`) |
| AC-4 | Section labels: one pattern (rows F-06) for every panel heading and sub-heading (Regras, Pendências, Fatos, Hipóteses, Conflitos, Tópicos de investigação, Decisões registradas) | harness | harness V3 (frames `ready`, `notready`) |
| AC-5 | Conversation: rows C-01 to C-07 pass (caption, bubble with the orange edge, textarea, counter, "Enviar" 48 px, spinner 16 px, "Não enviada" after a failed send) | fake + harness | `web/src/components/ConversationPanel.test.tsx` (existing, unchanged); harness V3 (frames `ready`, `digitando`, `carregando`, `erro`) |
| AC-6 | Human review: rows R-01 to R-05 pass; with no scenario only "Nenhum" shows, disabled, with the explanatory line | fake + harness | `web/src/components/HumanReviewPanel.test.tsx` (existing, unchanged, including `queryAllByRole("radio")` length 1); harness V3 (frames `vazio`, `ready`) |
| AC-7 | Readiness: rows D-01 to D-08 pass (chip 56 px with the status code, donut ring 16 contiguous, rule rows with the mapped names and "aprovada/falhou/não avaliada", callout) | fake + harness | `web/src/lib/visuals.test.ts::donut arcs are contiguous by result`; `web/src/components/ui/RuleDonut.test.tsx` (existing, unchanged); `web/src/components/ui/StatusChip.test.tsx::renders icon and text for every status`, `::icon is decorative and text is present` (edited, see below); `web/src/components/ReadinessPanel.test.tsx` (existing, unchanged); harness V3 (frames `ready`, `notready`, `unsupported`) |
| AC-8 | Pending items and topics: rows D-07, E-08 pass; pending cards read "R5 · Dado ausente" with the field label and the resolution; topic rows keep the "Usar pergunta" chip | fake + harness | `web/src/lib/labels.test.ts::blocker titles by type`, `::unknown values fall back to the raw text`; `web/src/components/TopicsPanel.test.tsx`, `web/src/components/ReadinessPanel.test.tsx` (existing, unchanged); harness V3 (frame `notready`) |
| AC-9 | Facts, hypotheses, conflict: rows E-01 to E-07 pass, including the two comparison frames that no fixture carries (`ready` with the stub hypotheses, `conflito`); fact, hypothesis and conflict stay distinct by text and shape | fake + harness | `web/src/components/EvidencePanel.test.tsx` (existing, unchanged); `web/src/lib/labels.test.ts::conflict sources are mapped`, `::fact value mapping for objectives`; harness V3, V5 |
| AC-10 | Scenarios: rows S-01 to S-09 pass; the capacity label shows the API figure and only with the bar; the card name follows the suffix rule; the disclaimer pill is inside the scenarios panel at the end | fake + harness | `web/src/lib/labels.test.ts::scenario name drops the suffix only when it equals term_months`; `web/src/components/ui/CapacityBar.test.tsx` (existing, unchanged) and `web/src/components/ScenariosPanel.test.tsx` (existing, unchanged); harness V3 (frame `ready`) |
| AC-11 | Debug footer: rows G-01 to G-05 pass; collapsed by default; the checkbox is still reachable by its label | fake + harness | `web/src/components/DebugPanel.test.tsx` (existing, unchanged); harness V3 (frames `ready`, `debug`) |
| AC-12 | 403 screen: row X-01 passes; the panel grid is not rendered, the real copy, the error code, the trace id with "copiar" and no retry show; no customer data | fake + harness | `web/src/components/ErrorBanner.test.tsx::shows copy and trace id and renders no data`, `::403 renders the access view and no retry` (existing, unchanged); `web/src/components/ErrorBanner.test.tsx::403 hides the panel grid` (new, same file); `web/src/components/DisclaimerBanner.test.tsx` (edited, see below); harness V3 (frame `negado`) |
| AC-13 | Error banner, skeletons and spinner: rows X-02 to X-04 pass; reduced motion still stops the animation | fake + harness | `web/src/components/ErrorBanner.test.tsx` (existing, unchanged); harness V3, V6 (frames `erro`, `timeout`, `carregando`) |
| AC-14 | Raw codes: every mapping of the section 1 table is applied; unknown values fall back to the raw text; no raw code is visible in any product frame outside the raw-code allow-list | fake + harness | `web/src/lib/labels.test.ts::maps every value set of the contracts`, `::unknown values fall back to the raw text`; harness V7 (the raw-code scan of `compare.mjs`) |
| AC-15 | Deliberate differences preserved: no element has the orange colour as text; the muted token is `#5A524B`; the top banner and "Autenticação simulada" show; copy of the 60 s timeout and of the 403 is the real one; "Enviar" is disabled while empty; "Nenhum" is the default review option; every allow-list entry the report used is listed with its reason and no unlisted difference remains | fake + harness | `web/src/test/tokens.test.ts::orange is never a text colour`, `::every text pair is at least 4.5:1` (existing, plus the new pairs); `web/src/components/DisclaimerBanner.test.tsx`; harness V3, V8 |
| AC-16 | Regression and scope: `npm test` passes (the 116 existing tests plus the new ones) with the only edits listed below; `npm run build` passes; nothing changes outside `web/src`, `scripts/fidelity`, the feature docs, the ADR-017 note and the STATUS row; no `package.json` or `package-lock.json` change; no request to a third-party host from the product | fake + harness | whole `npm test`; `web/src/test/bundle.test.ts`, `web/src/test/fonts.test.ts`, `web/src/test/no-raw-html.test.ts`, `web/src/state/storage.test.ts` (existing); harness V8 |

**Proof (added by us).** No criterion depends on a model provider or an agent under test. Every criterion is `fake` (fixtures, route answers, unit tests) or `fake + harness`. Expected final status: `success` without a live run.

**Live checks.** Live check: not applicable. RF-15 changes presentation and copy only; the real-model path was proven by RF-11 LV-1 and nothing it covers changes.

**Existing tests that change (the only edits; no behaviour assertion is weakened).**

| File | Edit | Why the markup changes |
|---|---|---|
| `web/src/components/ui/StatusChip.test.tsx` | In `renders icon and text for every status`, the expectation `(${status})` becomes the plain status code; `icon is decorative and text is present` keeps "Pronto para simular" (now visually hidden text) | The prototype chip shows the code alone; the parenthesised form is dropped |
| `web/src/components/DisclaimerBanner.test.tsx` | After the 403, the wait for the button "Enviar" becomes a wait for `getByTestId("error-banner")`; the disclaimer assertion is unchanged | The 403 view replaces the panel grid, so "Enviar" no longer exists in that state |
| `web/src/test/tokens.test.ts` | New text and background pairs are added to the contrast list | New element shapes (chips, pills) need contrast proof; nothing is removed |

Tests that select markup and are kept green without edits by the markup choices of section 3: `Header.test.tsx` (`getByLabelText("Gerente")` and `("Cliente")` through `htmlFor`/`id`, option names unchanged), `EvidencePanel.test.tsx` (hidden "Fato", badge "Hipótese (não confirmada)", `<span>Conflito</span>`, "bloqueante", `Corrigir` buttons, `data-kind`), `ScenariosPanel.test.tsx` (full label and `Prazo: N meses` as hidden text, `R$ n,nn` in exactly three elements per card, disclaimer inside the panel), `CapacityBar.test.tsx` (the label exists only with the bar, `capacidade` matches only the badge when capacity is 0), `RuleDonut.test.tsx` (four circles), `DebugPanel.test.tsx` (checkbox with `aria-label`, `event-row`, row classes, tabs), `HumanReviewPanel.test.tsx` (radio names, one radio when no scenario), `ConversationPanel.test.tsx` (label "Mensagem"), `ErrorBanner.test.tsx` (`error-banner`, `access-denied`, "copiar" button name, no `readiness-status` after 403). If an implementation detail still breaks one of these, the fix is in the markup; a test edit needs the owner's note.

**Verification script (for the implementer in phases 1 and 4 and for `verify-feature`, `playwright-cli`, headless Chromium).**

Bring-up (own ports, no database, no compose, no model, no key; the owner's compose project is never touched): choose the first free port above 8123 for the prototype and the first free port above 5173 for the product with `scripts/ports-check.sh`, and check again right before starting. Serve `docs/design/manager-workspace` with `python -m http.server <port> --bind 127.0.0.1` (needs network for `unpkg.com`: React 18.3.1 and Babel 7.29.0; the prototype fonts come from Google Fonts, the product's are self-hosted). In `web/`, set `VITE_API_BASE_URL=http://127.0.0.1:9` for the build, run `npm run build`, then `npx vite preview --port <port>`. Open the prototype at 1600 and 1100 wide and the product at 1440 and 1024 wide, as section 3 describes. If the network or a renderer is missing, AC-1 to AC-16 that depend on the harness are reported as not proven.

| Step | Starting state | Action | Expected result (what the verifier sees) | Proves |
|---|---|---|---|---|
| V1 | Both servers up | Run `measure-prototype.js` then `measure-product.js` for every frame and width, then `compare.mjs` | A measurement file per side, frame and width; no frame or row reported missing | AC-1 |
| V2 | After V1 | Run `side-by-side.js` | `side-by-side/<frame>-<width>.png` for every frame, the prototype on the left and the product on the right; open at least `ready`, `notready`, `negado` and `cabecalho-1024` at both widths | AC-1 |
| V3 | After V1 | Read `report.md` | Every row passes or is allowed by a named allow-list entry; zero unexplained failures; the count of rows per component (F, H, C, R, D, E, S, G, X) equals the number in the map | AC-2 to AC-13 |
| V4 | Frame `cabecalho-1024` | Select the longest seeded manager and customer at 1024 | The controls wrap under the title block as in the prototype; the document is not wider than the window | AC-3 |
| V5 | Frames `ready` and `conflito` | Read the evidence area | Fact cards in two columns, two hypothesis bubbles with the orange bottom edge and evidence chips, a conflict card with two source cards and the "bloqueante" tag; texts "Fato", "Conflito" exist for assistive technology | AC-9 |
| V6 | Frames `carregando`, `erro`, `timeout` | Send a message with the reply held, then fail it, then let it time out (60 s) | Pulse skeletons of the prototype's shapes; the spinner and "Enviando"; the graphite error banner with the copy by code and, for the timeout, "A API demorou demais para responder."; "Não enviada" under the message | AC-5, AC-13 |
| V7 | Every product frame | Read the raw-code scan of the report | No visible `REDUCE_INSTALLMENT`, `conditions_version`, `balance:`, `MISSING_FIELD`, `(PASS)` or similar; only the allowed identifiers | AC-14 |
| V8 | Every product frame | Read the deliberate-difference checks of the report and run `npm test` and `npm run build` | No orange text; muted `#5A524B`; the banner present; disabled "Enviar" when empty; 116 existing tests plus the new ones pass; no request leaves for a third-party host (network log) | AC-15, AC-16 |

Also check beyond the happy path: a scenario list with one scenario and a label whose suffix does not equal `term_months` (the label shows as received); capacity equal to zero (no bar, no capacity label, the badge stays); a fact value that is an unknown objective string (raw text); an unknown blocker type (title "Pendência"); `duration_ms = null` events; a very long manager id in the free-manager field; the 403 view followed by "Nova conversa" (the grid returns); reload with the font blocked (fallback stack, no overflow); reduced motion on.

**Hand-off tests.** RF-15 consumes the data of RF-09 through RF-11 and RF-13. The PRD has no cross-feature criteria section. The hand-off is "the data the screen already receives drives the new shapes and copy", proven without mocking the contract: `web/src/lib/labels.test.ts::maps every value set of the contracts` feeds the values found in the recorded fixtures (which `api/tests/contracts/test_web_fixtures.py` validates against the real models), and the harness renders the screen from those same fixtures. Where RF-15 is the provider: none (nothing consumes the screen).

**Test data and fixtures.** The existing `web/src/test/fixtures/*.json`; the stubs for hypotheses and the conflict are derived inside `measure-product.js` and are not committed as fixtures.

**Not tested here:** pixel equality (the comparison is by measured properties); cross-browser rendering (Chromium only); mobile layout; a dark theme; running the harness in CI (no network for `unpkg.com`); readiness and simulation correctness (RF-03, RF-04, RF-08, RF-09); the 116 existing tests are re-run, not rewritten.

## Expected gates (informational, applied by `gate-approver`)

- `schema`: not fired (no migration).
- `security`: expected to fire on `web/src/**` (and `web/index.html` only if it changes; not expected). Never autonomous: the approver prepares the dossier (no `dangerouslySetInnerHTML`, text-only rendering kept, no external request from the product, no secret in the bundle, storage unchanged, ADR-008 respected, the 403 view renders no customer data, the clipboard write limited to the trace id) and the owner adds the approval line by hand. `scripts/fidelity/**` calls only local URLs and the prototype's own `unpkg.com` loads, and reads no key.
- `dependencies`: not fired (`web/package.json` and `web/package-lock.json` do not change; `playwright-cli` is a global tool, not a project dependency).
- `adr`: no new ADR; the dated note on ADR-017 extends nothing and supersedes nothing, so it is autonomous under the owner's rule.
