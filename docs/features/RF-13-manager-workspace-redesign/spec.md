# RF-13. Manager Workspace visual redesign: Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split in the PRD) · Complexity: medium (frontend only, about 20 files, no API or data change; classified medium because of the number of components, the derived visuals and the browser verification) · Status: Draft · Date: 2026-12-09

Mode: batch, Auto-Accept, stage 2 after the owner confirmed the recommended defaults in chat ("Confirmo, escreva o spec") with two corrections (capacity bar scale, font files). The visual source of truth is the Claude Design project "Manager Workspace Prototype" (files `Manager Workspace.dc.html`, `Design System.dc.html`, `support.js`), read by the owner's main session through DesignSync and relayed to this spec as facts. This spec writer did not read those files itself, so every geometry and token below comes from that relay and is marked as such where a value was not relayed. The prototype is the source for geometry and tokens, never for data.

## 1. Technical Overview

**What.** The RF-11 screen (`web/`) restyled to the prototype: a design-token layer in plain CSS, the self-hosted Hanken Grotesk font, a desktop 1440 layout (3 columns) and a tablet 1024 layout (2 columns), and four visuals derived only from data `POST /messages` and `GET /debug/runs/{trace_id}` already return: a status chip, a rule donut, a capacity bar and timeline bars. Every behaviour, copy of record, contract, rule and request of RF-11 stays (ADR-016 stays).

**Why.** PRD section 7 now requires the screen to follow the Manager Workspace design system: orange only fills and graphite writes, WCAG AA contrast, desktop 1440 and tablet 1024 layouts, every state shown with icon and text, and no external font or asset request from the browser. RF-13 is the only feature that changes how the screen looks, so it must prove that it changed nothing else.

**Scope.**

**Included:**
- Core feature: tokens, font, layouts, restyle of every RF-11 component, the four derived visuals, the nine prototype frames, and the browser verification script with screenshots as evidence.
- Cross-cutting: the disclaimer "Valores fictícios, não são ofertas" stays visible in every state and inside the scenarios panel (security T11, RF-11 AC-1); facts, hypotheses and conflicts stay visually distinct with text label and shape (RF-11 AC-4); untrusted text stays text (RF-11 AC-12); money stays integer cents (ADR-007) with one owner-accepted geometry-only exception (section 3, ADR-017).
- Input contracts (Consumes, from RF-11 and RF-09): `DecisionResponse` (`readiness.status`, `readiness.rules[{rule_id, result}]`, `simulation.status`, `simulation.monthly_capacity_cents`, `simulation.scenarios[{label, term_months, installment_cents, charges_cents, total_cents, fits_capacity}]`, `evidence`, `investigation_topics`), the error body and `ApiError` (`kind`, `status`, `code`, `traceId`), `DebugRun.events[{ts, event, step, status, component, duration_ms, error_code, data}]`, `/healthz`. No new field is requested from the API.
- Output contracts (Provides): none. No later feature consumes the visuals.
- Build and serving: two `.woff2` files and a licence file in `web/public/fonts`, served by the existing nginx image.

**Deferred:** none from the PRD row. Left for a later feature if the owner asks: dark theme, logos or brand assets, new screens, animations beyond the loading skeleton and spinner (all PRD section 6).

**Excluded:** any change to `api/**`, `mcp-server/**`, `db/**`, contracts, readiness or simulation rules, the 60 s timeout, request handling, the reducer's behaviour, the storage keys, `docker-compose.yml`, CI, and any npm dependency. None of the prototype's sample data is copied (section 3, "Prototype elements not copied").

**Requirements / Business Rules.**
- Tokens (relayed from the prototype): action orange `#FF6A13`; off-white `#EEE9E1`; page white with a 48 px grid drawn by lines `rgba(43,42,40,.045)`; graphite `#2B2A28`; warm grey `#8C8279` (dividers only); small text `#6B635B` in the prototype; light grey `#D9D6D2` (tracks, disabled, skeletons); electric blue `#2B3FFF` (only the sparkle mark and the 3 px focus ring); taupe `#8A7B70` (page frame). Radii: panels 32, inner cards 24 to 28, pills 999.
- Colour roles: orange is a fill, never a text colour; text on orange is graphite (about 5.0:1); blue is used only for the sparkle mark and the focus ring; nothing is conveyed by colour alone (icon and text on every state).
- Contrast: every text and its background is at least 4.5:1, measured by a test, not trusted from the prototype. By hand, `#6B635B` on `#EEE9E1` is about 3.9:1 and fails, so the muted text token must be darkened (a value near `#5A524B`, about 5:1, `(inferred)`; the final value is the lightest one that the contrast test accepts). An orange word as heading text (about 1.9:1 on off-white) also fails, see "not copied".
- Type: Hanken Grotesk 300, 400, 500, 600 and italic 300; `h1` 44 px weight 300; section labels 11 px uppercase with letter-spacing .2em in the muted token, followed by a 1 px divider; big values italic 300 (installment 60 px with a small "R$"); callouts italic 300 26 px graphite.
- Layout 1440: grid `360px / minmax(0,1fr) / 400px`, gap 24. Left: Conversa and Revisão humana. Centre: Prontidão and Contexto e evidências, with the investigation topics inside the same visual block. Right: Cenários de simulação. Debug is a full-width footer panel under the grid.
- Layout 1024: columns `300px / fluid`; the scenarios panel spans the full row below. The 3-column layout applies from a breakpoint of 1200 px up `(inferred)`; the app keeps `min-width: 1024px`.
- Derived visuals (all from data already in the response; the formulas live in `web/src/lib/visuals.ts`, pure and tested):
  - Status chip from `readiness.status`: READY orange fill with graphite text and a check icon; NOT_READY white with a graphite border and an orange "!" disc; UNSUPPORTED light grey with an arrow icon; ERROR graphite fill with white text and an orange "!" disc `(inferred, the prototype has no ERROR chip)`. The chip is 56 px high and keeps the status code in the text, as RF-11 does.
  - Rule donut, 104 px: one segment per entry of `readiness.rules`, in the order received, `N = rules.length` (5 in practice). `PASS` orange, `BLOCK` graphite, `SKIPPED` light grey. Centre text "n/N" where n is the number of `PASS`. Not drawn when `rules` is empty or the status is UNSUPPORTED (RF-11 shows no rules then). The SVG has `role="img"` and an `aria-label` with the same counts; the rule pills below are the text equivalent. Each rule row is a pill with a 32 px icon disc (check, x, dash), the rule id, the result word in pt-BR and the raw code, so `R1`, `PASS` and the existing assertions stay in the DOM.
  - Capacity bar, one per scenario of a `SUCCESS` simulation, all on ONE common scale (owner decision): `scale = max(max(installment_cents over all scenarios), monthly_capacity_cents) x 1.2`; the bar fills `installment_cents / scale`; the dark mark sits at `monthly_capacity_cents / scale`. The ratio is pure geometry: it is converted to a CSS percentage only, never shown as a number, never stored and never used to decide. "cabe na capacidade" and "não cabe na capacidade" still come only from `fits_capacity` (DP-01: nothing is hidden or excluded). If `monthly_capacity_cents` is not a positive safe integer, no bar is drawn and the badge remains.
  - Timeline bars from `DebugRun.events`: per ADR-015 `ts` is the event end, so `start = ts - duration_ms`; offset = `(start - earliest start) / (latest ts - earliest start)` and width = `duration_ms / span`, with a minimum of 2% so a zero-duration event is visible. An event with `duration_ms = null` is drawn as a 2% tick at its `ts`. If the span is zero or a timestamp does not parse, bars stack in order by cumulative duration. Colour: orange for `llm.call`, graphite for every other event `(inferred: the prototype says orange for llm calls and graphite for tools)`. The row also shows duration, tokens (`input_tokens + output_tokens` of the event data, only when both are numbers, else "-") and cost (`cost_usd` when it is a number, shown as text as received, else "-"). Nothing is summed or divided for display.
  - Customer avatar: initials of the selected customer's seeded name (first and last word, for example "Ana Exemplo Souza" gives "AS") inside a 3 to 4 px orange ring `(inferred rule for the initials)`.
- Nothing is animated except the existing skeleton shimmer and spinner (PRD section 6); `prefers-reduced-motion` turns those off too `(inferred)`.

**Requirements / UX Flows.** Identical to RF-11 flows 1 to 8 (RF-11 spec section 1). Only presentation changes:
1. First load: sparkle kicker "Copiloto de renegociação" (new chrome copy, from the prototype), `h1` "Manager Workspace" in graphite with the last word marked by an orange highlight bar behind it (fill, not text colour), the disclaimer banner and the "Autenticação simulada (POC): não é login real" label, select pills 48 px high, the avatar and the outlined pill "+ Nova conversa" (the label text stays "Nova conversa", the "+" is an icon).
2. Debug is collapsed by default: the toggle "Depuração" (off by default, RF-11 flow 7) is the collapsed state; on, the footer panel shows the pill-row timeline, the runs tab and the metrics tab. A `404` still shows "Depuração desativada no servidor".
3. Errors: the error banner is graphite with an orange "!" disc, the message copy of RF-11 by `error_code`, the trace id with a "copiar" pill (writes the trace id to the clipboard, a local action, no request; new `(inferred)` interaction, harmless, since the trace id is not customer data) and the orange "Tentar novamente" pill only where RF-11 shows retry today (never for 400, 401, 403). For an HTTP 403 the banner is replaced by the access-denied view: a giant italic "403" (decorative text), the RF-11 copy "Este gerente não tem acesso a este cliente." as the title with no orange text, and no customer data.
4. Readiness callout, italic 26 px under the chip: READY "pronto para simular", NOT_READY "atenção", UNSUPPORTED "fora do escopo", ERROR "atenção" (new copy; mapping `(inferred)`).

**Error Handling.** No new failure path. Cases and their visuals:

| Case | Detection | What the manager sees (RF-13) |
|---|---|---|
| Network or CORS failure | `ApiError.kind = network` | Graphite banner, "Não foi possível falar com a API.", configured API URL, retry pill (frame "erro de API") |
| Timeout 60 s | `ApiError.kind = timeout` | Graphite banner, "A API demorou demais para responder." (the real 60 s copy), retry pill (frame "tempo esgotado") |
| 403 (`NOT_AUTHORIZED`, `SESSION_CUSTOMER_MISMATCH`) | `ApiError.status = 403` | Access-denied view, RF-11 copy, trace id, no data, no retry |
| Other `error_code` | `ApiError.code` | Graphite banner with the RF-11 copy by code |
| Font file fails to load | browser | System fallback stack; layout still works `(inferred)` |
| Missing or invalid visual input (empty `rules`, `monthly_capacity_cents` not positive, null durations, unparsable `ts`) | pure functions | The visual is omitted or degraded as described above; the text of RF-11 is always still there |

## 2. Architecture Impact

**Affected components:** `web/index.html`; `web/public/fonts/*` (new); `web/src/styles.css` and `web/src/styles/*.css` (new); `web/src/App.tsx`; every component in `web/src/components/*.tsx`; `web/src/components/ui/*` (new); `web/src/lib/visuals.ts` (new); `web/src/lib/money.ts` (one presentational helper); `web/src/copy/pt-BR.ts` (new chrome strings only); `web/src/**/*.test.ts(x)` (new tests; existing ones unchanged); `docs/adr/ADR-017-design-tokens-plain-css-self-hosted-font.md`; `docs/design/manager-workspace/*` (verbatim prototype copy, owner/main session); `README.md` (run notes); `docs/STATUS.md` (RF-13 row only). Nothing under `api/`, `mcp-server/`, `db/`, `docker-compose.yml` or `.github/`.

```mermaid
flowchart LR
    Manager["Manager"] --> App["web/src/App.tsx"]
    App --> Panels["Panels: restyled RF-11 components"]
    Panels --> Ui["web/src/components/ui: StatusChip, RuleDonut, CapacityBar, TimelineBars, Icon"]
    Ui --> Visuals["web/src/lib/visuals.ts: pure derivations"]
    Panels --> Copy["web/src/copy/pt-BR.ts"]
    Panels --> Store["state: reducer and session context, unchanged"]
    Store --> Client["web/src/api/client.ts, unchanged"]
    Client -->|"POST /messages, GET /debug/*"| API["FastAPI api, unchanged"]
    App --> Css["web/src/styles.css imports styles/tokens.css, base.css, layout.css, components.css"]
    Css --> Fonts["web/public/fonts: 2 variable woff2 and OFL.txt"]
```

**Patterns followed (observed):**
- Plain CSS with variables in one stylesheet, no UI kit (RF-11 spec section 3; `web/src/styles.css`).
- Small presentational components with text rendered as React text nodes, no `dangerouslySetInnerHTML` (`web/src/test/no-raw-html.test.ts`); all user-facing text in `web/src/copy/pt-BR.ts`.
- Tests find elements by text, role, `data-testid`, `data-resolution`, `data-kind` and the classes `status-error`, `status-retry`, `slowest` (`web/src/components/*.test.tsx`); the vitest run uses `css: false` (`web/vite.config.ts`), so tests do not see styles.
- Money as integer cents formatted in one utility (`web/src/lib/money.ts`).
- `web/Dockerfile` copies the whole project, so `web/public` reaches the build and nginx serves it; the build arg `VITE_API_BASE_URL` is untouched.
- Browser verification with `playwright-cli` headless against the fake-LLM stack (`scripts/web-e2e-up.sh`, RF-11 spec section 7).
- Fixtures recorded from the real stack and validated by Python (`web/src/test/fixtures/*.json`, `api/tests/contracts/test_web_fixtures.py`); reused here as the hand-off data.

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| CSS architecture | Plain CSS; tokens as custom properties in `styles/tokens.css`; `styles.css` stays the entry and `@import`s the partials | CSS modules, Tailwind | No new dependency and no component rewrite; global class names stay |
| Font | Hanken Grotesk, two variable `.woff2` (roman, italic; weights 300 to 600) in `web/public/fonts`, `OFL.txt`, `@font-face` with `font-display: swap`, `<link rel="preload">` for the roman file, system fallback | Google Fonts, npm font package, static files per weight | No third-party request and no dependency; the files must be obtained and their licence kept in the repo |
| Capacity bar scale | One common scale per response, `max(all installment_cents, monthly_capacity_cents) x 1.2`, dark mark at `monthly_capacity_cents / scale`; pure geometry, never shown as a number, `fits_capacity` decides the label | Each bar on its own scale; a badge only | Bars are comparable; adds one division on integers, an explicit owner-accepted exception to "the UI does no financial calculation" (ADR-007), recorded in ADR-017 |
| Derived visuals | Pure functions in `web/src/lib/visuals.ts` with the input from the typed contracts; components only draw | Computing inside components | Testable without a DOM; one more module |
| Embedded topics | `TopicsPanel` keeps its component, region name and `data-testid="topics"`, restyled to sit inside the centre block under the evidence | Moving topics into `EvidencePanel` | No test or heading change; the "one panel" look is CSS only |
| Visually hidden full money text | The big installment value shows a split "R$" plus number as `aria-hidden`, and the full "R$ 1.234,56" as visually hidden text | Splitting the text only | Keeps the exact-text assertions and screen-reader reading (`ScenariosPanel.test.tsx` expects three elements matching `R$ n,nn` per card) |
| Verification | `playwright-cli` headless: nine frames at 1440 and 1024 plus extras, token, font and contrast assertions; screenshots as evidence compared by checklist; no pixel diff in CI | Pixel diff, Playwright test runner in the repo | Cheap and stable; relies on a human-read checklist |
| Contrast test | A vitest test reads `tokens.css` and computes WCAG contrast of every text and background token pair | Browser only | Fast and deterministic in CI; the browser step re-checks computed colours on the real page |

**ADR:** ADR-017 "Design tokens in plain CSS, self-hosted Hanken Grotesk, and one geometry-only exception to 'the UI does no financial calculation'" is written with this spec (`docs/adr/ADR-017-design-tokens-plain-css-self-hosted-font.md`, extends nothing, supersedes nothing). It is autonomous under the owner's `adr` rule; it does not reverse or supersede an earlier ADR.

**Prototype elements not copied (conflicts with the product or with RF-11, each checked against the repository).**

| Prototype shows | The product keeps | Checked in |
|---|---|---|
| Invented manager and customer names | The seeded names: "Gerente Exemplo Um/Dois", "Ana Exemplo Souza", "Bruno Teste Lima", "Carla Modelo Alves", "Diego Amostra Reis", "Elisa Ficticia Prado" | `web/src/config/demo.ts` |
| Invented rule names | The real ids R1..R5 from the API; the only names in the repository are the Go comments (R1 contract identified, R2 balance fresh, R3 conditions consulted, R4 objective confirmed, R5 monthly capacity declared and confirmed). The UI shows the id, the result and a short pt-BR descriptor taken from those meanings (new copy, `(inferred)`, flagged for owner review) | `mcp-server/internal/readiness/types.go`, `web/src/components/ReadinessPanel.tsx` |
| Invented debug event names | The real ones: `llm.call`, `mcp.call`, `node.context_intelligence`, `node.decision`, `rag.search`, `authz.check`, `readiness.result`, and so on, as received | `web/src/test/fixtures/debug_run.json` |
| A 30 s timeout text | The real 60 s: "A API demorou demais para responder." and `REQUEST_TIMEOUT_MS = 60_000` | `web/src/config/env.ts`, `web/src/copy/pt-BR.ts` |
| The income conflict shown as non-blocking | The real product: a blocking conflict tagged "bloqueante" (scenario 3, RF-11 AC-4, AC-5) | `web/src/components/EvidencePanel.tsx`, `web/src/test/fixtures/scenario3_income_conflict.json` |
| A different 403 wording and a different code | RF-11 copy "Este gerente não tem acesso a este cliente." for `NOT_AUTHORIZED` and `SESSION_CUSTOMER_MISMATCH`; the server message is never shown | `web/src/copy/pt-BR.ts`, `api/app/http/errors.py` |
| Orange words as text in headings (the `h1` and the 403 title) | PRD section 7: "orange only fills and graphite writes"; orange on off-white is about 1.9:1. The emphasised word is graphite over an orange highlight bar `(inferred)` | PRD section 7, this spec's contrast rule |
| Muted text `#6B635B` on off-white panels | Darker muted token that passes 4.5:1 (about 3.9:1 by hand for the prototype value) `(inferred value)` | contrast test |

Sample figures, amounts, names and texts of the prototype are never used as data or copy; only chrome labels that carry no data (kicker, callouts, "copiar") are new copy.

**Assumptions** (each inference is marked `(inferred)`; the first item holds the owner decisions):
- Owner-confirmed (batch Auto-Accept after the owner's "Confirmo, escreva o spec"): restyle only, no API, contract, rule or behaviour change (ADR-016 stays); visuals only from data the API returns; plain CSS tokens; Hanken Grotesk self-hosted as two variable `.woff2` (roman and italic, 300 to 600) plus `OFL.txt` in `web/public/fonts`; capacity bar on one common scale with the dark mark at `capacity / scale` and the owner-accepted geometry-only exception; `playwright-cli` headless verification with screenshots compared by checklist; the 87 RF-11 web tests stay green; no live check; the verbatim copy of the three prototype files is made by the owner's main session; expected gates are `security` and no `dependencies`.
- Policy row "Any interview question: take the recommended answer" produced: the colour-role rules, the two-column breakpoint at 1200 px, the ERROR chip, the callout mapping, the timeline colours, the avatar initials, the descriptors for R1..R5, the trace-id copy pill, the muted token value, the file names below, the reduced-motion rule. Each is marked `(inferred)` where it appears and can be overridden.
- The font files' exact names are `HankenGrotesk-Variable.woff2` and `HankenGrotesk-Italic-Variable.woff2` `(inferred)`. Obtaining them (the SIL OFL release of Hanken Grotesk) and recording their source and checksum in `OFL.txt` is a plan step; nothing is fetched by this spec.
- The 48 px page grid and the taupe page frame are drawn on `body` and the app wrapper in CSS only `(inferred)`.
- The prototype's nine frames map to real states: vazio (first load), carregando (reply pending), READY (`cus-001`), NOT_READY (`cus-002`), UNSUPPORTED (`cus-005`), erro de API (network failure), tempo esgotado (60 s timeout), acesso negado (`mgr-002` on `cus-001`), depuração (toggle on after a run). Extras from the real scenarios: income conflict (`cus-003`) and stale balance (`cus-004`).
- Frames that need a failure are produced by Playwright route interception or an API stop; the timeout frame uses the browser clock advanced by 60 s, or a real 60 s wait if the tool cannot control the clock `(inferred)`.
- The clipboard write of the trace id needs a secure context; on `http://localhost` it works, elsewhere the pill is hidden when `navigator.clipboard` is missing `(inferred)`.
- `ts` of a debug event is its end time (ADR-015: start = `ts` minus `duration_ms`).
- `llm.call` events report `input_tokens`, `output_tokens` and `cost_usd`, with `cost_usd` possibly `null` (observed in `debug_run.json`).

**PRD traceability.**

| PRD block | Part of the spec |
|---|---|
| Section 4, RF-13 row: tokens, orange as action colour only, blue only for the mark and focus ring | Section 1 rules "Tokens", "Colour roles"; AC-1 |
| Section 4: self-hosted Hanken Grotesk, `web/public/fonts`, OFL, no npm package, no third-party request | AC-2 |
| Section 4: desktop 1440 (3 columns) and tablet 1024 (2 columns) | AC-3, AC-4 |
| Section 4: status chip, rule donut, capacity pill bar, timeline bars from API data only | AC-5, AC-6, AC-9; section 3 exception |
| Section 4: WCAG AA at least 4.5:1, icon plus text on every state | AC-1, AC-12 |
| Section 4: seeded names, real rule names, real event names, 60 s timeout stay; no prototype sample data | Section 3 "not copied"; AC-13 |
| Section 4: `playwright-cli` script, 8 states plus debug at 1440 and 1024 (the owner's relay counts nine frames, the eight states plus debug), assert tokens, font, contrast | AC-14; section 7 script |
| Section 4: the 87 RF-11 web tests stay green; no change to API, contracts, rules, behaviour | AC-13 |
| Section 5 (wave 5, depends on RF-11) | Section 1 Consumes |
| Section 6 (RF-13 out of scope: dark theme, logos, new screens, animations, API change) | Section 1 Excluded |
| Section 7 (screen follows the design system; no external font or asset request) | AC-1, AC-2, AC-12 |
| ADR-007, ADR-016, ADR-015, DP-01, security T11 | Section 1 rules, section 3, AC-7, AC-13 |

## 4. Component Overview

**Frontend (`web/`).**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `web/public/fonts/HankenGrotesk-Variable.woff2` | New | Roman font | Weights 300 to 600, self-hosted |
| `web/public/fonts/HankenGrotesk-Italic-Variable.woff2` | New | Italic font | Italic 300 for big values and callouts |
| `web/public/fonts/OFL.txt` | New | Licence | SIL OFL 1.1 text, source and checksum of the two files |
| `web/index.html` | Modified | Document shell | Preload of the roman font; no external link |
| `web/src/styles.css` | Modified | Stylesheet entry | `@import` of the partials; keeps focus, `sr-only`, skeleton and spinner rules |
| `web/src/styles/tokens.css` | New | Tokens | `@font-face`, custom properties for colour, type, radius, spacing, focus ring |
| `web/src/styles/base.css` | New | Base | Body, 48 px grid, page frame, typography, section labels, buttons, pills, inputs |
| `web/src/styles/layout.css` | New | Layout | Desktop 3 columns, tablet 2 columns, footer debug, 1200 px breakpoint |
| `web/src/styles/components.css` | New | Components | Panels, chips, donut, bars, bubbles, banners, timeline rows |
| `web/src/App.tsx` | Modified | Screen | New grid wrappers (left, centre, right, footer), same components and live region |
| `web/src/components/Header.tsx` | Modified | Identity | Sparkle kicker, `h1` highlight, select pills, avatar with initials, "+ Nova conversa" pill |
| `web/src/components/DisclaimerBanner.tsx` | Modified | Disclaimer | Restyle only; keeps `role="note"`, `aria-label="Aviso"` and both texts |
| `web/src/components/Panel.tsx` | Modified | Panel frame | Section-label heading style, radius and spacing; keeps `aria-labelledby`, `aria-busy`, `data-testid` |
| `web/src/components/ConversationPanel.tsx` | Modified | Conversation | Message bubbles, composer pill, counter, outcome line |
| `web/src/components/ReadinessPanel.tsx` | Modified | Readiness | Chip, callout, donut and rule pills, grouped blockers; keeps ids, `data-resolution`, `readiness-status`, `human-referral` |
| `web/src/components/EvidencePanel.tsx` | Modified | Evidence | Facts grid, hypothesis bubbles with orange bottom border, conflicts; keeps labels and `data-kind` |
| `web/src/components/TopicsPanel.tsx` | Modified | Topics | Cards embedded under the evidence; keeps region name and text |
| `web/src/components/ScenariosPanel.tsx` | Modified | Scenarios | Cards with big italic installment, capacity bar, badge, disclaimer; keeps `scenario` test id and texts |
| `web/src/components/HumanReviewPanel.tsx` | Modified | Decision | Restyle only; keeps the label "Decisão do gerente: a IA não decide. Nada é contratado." |
| `web/src/components/DebugPanel.tsx` | Modified | Debug | Full-width footer, collapsed by default, pill-row timeline with bars, tokens and cost; keeps classes and test ids |
| `web/src/components/ErrorBanner.tsx` | Modified | Errors | Graphite banner, trace-id copy pill, retry pill, access-denied view for HTTP 403 |
| `web/src/components/ui/Icon.tsx` | New | Icons | Inline SVG set: sparkle, check, x, dash, arrow, "!" disc, plus; decorative (`aria-hidden`) |
| `web/src/components/ui/StatusChip.tsx` | New | Status chip | Chip by `readiness.status` with icon and text |
| `web/src/components/ui/RuleDonut.tsx` | New | Rule donut | SVG with `role="img"`, `aria-label`, "n/N" centre |
| `web/src/components/ui/CapacityBar.tsx` | New | Capacity bar | Fill and mark from the common scale; no number shown |
| `web/src/components/ui/TimelineBars.tsx` | New | Timeline bar | One bar per event from offset and width |
| `web/src/lib/visuals.ts` | New | Derivations | `donutSegments`, `capacityScale`, `capacityFill`, `timelineLayout`, `initials`; pure |
| `web/src/lib/money.ts` | Modified | Money | `formatCentsParts` (currency symbol and number split, same digits as `formatCents`); no new arithmetic |
| `web/src/copy/pt-BR.ts` | Modified | Copy | Kicker, callouts, rule descriptors and result words, "copiar", ARIA labels; existing keys unchanged |

**Tests and docs.**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `web/src/lib/visuals.test.ts` | New | Unit | Donut, scale, fill, timeline, initials, on the recorded fixtures and edge cases |
| `web/src/components/ui/*.test.tsx` | New | Component | Chip variants, donut label, capacity bar without number, timeline bar styles |
| `web/src/test/tokens.test.ts` | New | Contrast | Reads `tokens.css`; every text and background pair is at least 4.5:1; orange never a text colour |
| `web/src/test/fonts.test.ts` | New | Font and no external URL | Files and `OFL.txt` exist; `index.html` and the CSS contain no `http` URL |
| `web/src/lib/money.test.ts` | Modified | Money | One test for `formatCentsParts` |
| `docs/features/RF-13-manager-workspace-redesign/evidence/*` | New | Evidence | Screenshots and the checklist produced by the browser script |
| `docs/design/manager-workspace/*` | New (owner/main session) | Design record | Verbatim copy of the three prototype files |
| `docs/adr/ADR-017-design-tokens-plain-css-self-hosted-font.md` | New | ADR | Decision, alternatives, consequences, the exception |
| `README.md` | Modified | Docs | How to run the visual verification |
| `docs/STATUS.md` | Modified | Status | RF-13 row only |

## 5. API Contracts

RF-13 exposes no endpoint and changes none. It consumes the contracts of RF-09 and the types of `web/src/api/types.ts` exactly as they are. The derived visuals read these existing fields only:

```json
{
  "readiness": { "status": "READY", "rules": [{ "rule_id": "R1", "result": "PASS" }] },
  "simulation": {
    "status": "SUCCESS",
    "monthly_capacity_cents": 120000,
    "scenarios": [{ "label": "...", "installment_cents": 98000, "fits_capacity": true }]
  }
}
```

```json
{
  "events": [{ "ts": "2026-12-08T22:09:13.276034Z", "event": "llm.call", "duration_ms": 0,
               "data": { "input_tokens": 325, "output_tokens": 51, "cost_usd": null } }]
}
```

(Shapes only, values illustrative; the recorded fixtures are the data of record.) No new request, header or field.

## 6. Data Model

Not applicable: no storage, schema or migration. `localStorage` and `sessionStorage` keep exactly what RF-11 AC-15 allows (ids and the debug toggle); the visuals store nothing.

## 7. Testing Strategy

Criteria are numbered by this spec (the PRD has no per-feature criteria block for RF-13; the criteria derive from the PRD section 4 row and section 7, the same approach as RF-09 and RF-11). `(inferred)` Unit and component tests live next to the code and run with `npm test`; "Browser" is the verification script below, run with `playwright-cli` in headless Chromium. Total: 14 criteria.

| ID | Criterion | Proof | Tests |
|---|---|---|---|
| AC-1 | Tokens: the relayed palette, type and radii exist as CSS custom properties; orange is used only as a fill and never as a text colour; text on orange is graphite; blue appears only on the sparkle mark and the focus ring; every text/background pair is at least 4.5:1 | fake + browser | `web/src/test/tokens.test.ts::declares the design tokens`, `::orange is never a text colour`, `::every text pair is at least 4.5:1`; browser V3, V5 |
| AC-2 | Font: Hanken Grotesk is self-hosted from `web/public/fonts` (two variable `.woff2` plus `OFL.txt`), is the computed font of the page, and the browser makes no request to a third-party host; no npm font package | fake + browser | `web/src/test/fonts.test.ts::font files and licence are present`, `::no external url in html or css`; browser V2 |
| AC-3 | Desktop 1440: three columns `360px / fluid / 400px` with gap 24; left Conversa and Revisão humana, centre Prontidão and Contexto e evidências with topics, right Cenários; Debug as a full-width footer | browser | browser V4, V6 |
| AC-4 | Tablet 1024: columns `300px / fluid`; the scenarios panel spans the full row below; no horizontal scrolling | browser | browser V4, V6 |
| AC-5 | Status chip and rule donut: the chip follows `readiness.status` with icon and text; the donut has one segment per rule, orange passed, graphite blocked, light grey skipped, centre "n/N", an `aria-label` and the rule pills as text equivalent; none for UNSUPPORTED or empty rules | fake + browser | `web/src/lib/visuals.test.ts::donut segments follow rule results`, `::donut is omitted without rules`; `web/src/components/ui/StatusChip.test.tsx::renders icon and text for every status`; `web/src/components/ui/RuleDonut.test.tsx::has an accessible label and counts`; `web/src/components/ReadinessPanel.test.tsx` (existing, unchanged); browser V4, V7 |
| AC-6 | Capacity bar: all scenarios share one scale `max(all installments, capacity) x 1.2`; the mark is at `capacity / scale`; no ratio or percentage is rendered as text; the "cabe / não cabe" label still comes only from `fits_capacity`; no bar when capacity is not positive; no scenario hidden | fake + browser | `web/src/lib/visuals.test.ts::capacity scale is shared by all scenarios`, `::mark sits at capacity over scale`, `::no bar without positive capacity`; `web/src/components/ui/CapacityBar.test.tsx::shows no number`, `::label comes from fits_capacity`; `web/src/components/ScenariosPanel.test.tsx` (existing); browser V4 |
| AC-7 | Scenarios: BRL values, big installment with a small "R$", the disclaimer inside the panel, numbers only when `SUCCESS`; the exact "R$ n,nn" text stays in the DOM (three per card) | fake + browser | `web/src/lib/money.test.ts::formatCentsParts matches formatCents`; `web/src/components/ScenariosPanel.test.tsx::renders every scenario with fits capacity badge`, `::repeats the disclaimer inside the panel` (existing); browser V4 |
| AC-8 | Evidence and topics keep their kinds with text label and shape: facts with source and confirmed state, hypotheses as bubbles with an orange bottom border and the label "Hipótese (não confirmada)", conflicts with "bloqueante"; topics sit inside the centre block with "Usar pergunta" | fake + browser | `web/src/components/EvidencePanel.test.tsx`, `web/src/components/TopicsPanel.test.tsx` (existing, unchanged); browser V4 (frames READY, NOT_READY, conflict extra) |
| AC-9 | Debug footer: collapsed by default; when on, the timeline shows per event the name, a bar (orange for `llm.call`, graphite otherwise) positioned by `ts - duration_ms` and sized by `duration_ms`, the duration, tokens and cost as text; real event names; errors and the slowest step still highlighted; event data still text | fake + browser | `web/src/lib/visuals.test.ts::timeline offsets and widths from ts and duration`, `::null duration is a tick`, `::falls back to stacked bars`; `web/src/components/ui/TimelineBars.test.tsx::colours llm calls orange and others graphite`; `web/src/components/DebugPanel.test.tsx` (existing, unchanged); browser V4 (frame depuração) |
| AC-10 | Header and identity: sparkle kicker, graphite `h1` with an orange highlight bar, select pills, avatar with initials in an orange ring, "+ Nova conversa"; the disclaimer and the "Autenticação simulada (POC): não é login real" label stay visible in every state; seeded names only | fake + browser | `web/src/lib/visuals.test.ts::initials from seeded names`; `web/src/components/Header.test.tsx`, `web/src/components/DisclaimerBanner.test.tsx` (existing); browser V4, V9 |
| AC-11 | Error states: graphite banner with an orange "!" disc, RF-11 copy by code, trace id with a copy pill, retry pill only where RF-11 allows retry; HTTP 403 shows the access-denied view with the RF-11 copy and no data; the timeout copy is the real 60 s one | fake + browser | `web/src/components/ErrorBanner.test.tsx` (existing) and `::copy pill writes the trace id`, `::403 renders the access view and no retry` (new, same file); browser V4 (frames erro de API, tempo esgotado, acesso negado) |
| AC-12 | Accessibility: icon and text on every state; the focus ring is a 3 px blue ring on every control; keyboard operable; landmarks, headings and live region unchanged; reduced motion honoured | fake + browser | `web/src/App.test.tsx` (existing); `web/src/components/ui/StatusChip.test.tsx::icon is decorative and text is present`; browser V7, V8 |
| AC-13 | Behaviour unchanged: the 87 RF-11 web tests pass without edits; no change in `api/`, `mcp-server/`, contracts, `package.json` or `package-lock.json`; no prototype sample data (names, rule names, event names, 30 s text, non-blocking conflict, 403 wording) is shown | fake + browser | whole `npm test` (87 existing plus the new tests); `web/src/test/bundle.test.ts`, `web/src/test/no-raw-html.test.ts`, `web/src/state/storage.test.ts` (existing); browser V9 |
| AC-14 | Visual evidence: the nine frames (vazio, carregando, READY, NOT_READY, UNSUPPORTED, erro de API, tempo esgotado, acesso negado, depuração) plus income conflict and stale balance are captured at 1440 and 1024 as screenshots, compared with the prototype by a written checklist, and stored under `docs/features/RF-13-manager-workspace-redesign/evidence/` | browser | browser V4 |

**Proof (added by us).** No criterion depends on a model provider or an agent under test: the visuals depend on the shape of the response, not on which model wrote it. All criteria are proven with the fake model (`fake`, or `fake + browser`). Expected final status: `success` without a live run.

**Live checks.** Live check: not applicable. RF-13 changes presentation only; the real-model path was proven by RF-11 LV-1 and nothing it covers changes.

**Verification script (for `verify-feature`, `playwright-cli`, headless Chromium).**

Bring-up (own database, ports and env file, never the shared stack; same as RF-11): copy `.env.local` from the main checkout into the worktree, set `POSTGRES_DB=agente_itau_claude_rf13_ui` and the first free port above each default (check with `scripts/ports-check.sh` and again right before starting), then run `bash scripts/web-e2e-up.sh` (real stack, fake LLM, web build on `WEB_PORT`). Frames that need a failure use Playwright route interception or stopping the API, as RF-11 documents. Open `http://localhost:<WEB_PORT>` at 1440 x 900, then repeat the visual steps at 1024 x 768. A failure to bring up the stack leaves AC-3 to AC-14 unproven and is reported as such.

| Step | Starting state | Action | Expected result (what the manager sees) | Proves |
|---|---|---|---|---|
| V1 | Fresh load, stack up | Open the page and wait for the health line | The page renders from the web origin with the disclaimer "Valores fictícios, não são ofertas", the "Autenticação simulada (POC): não é login real" label, "Gerente Exemplo Um" and "Ana Exemplo Souza" selected and every panel in its empty state; no console error | AC-10, AC-13 |
| V2 | After V1 | Read the network log and the page fonts | Every request goes to the web origin or the configured API; none to a third-party host; the page text is drawn in Hanken Grotesk (font loaded, not the fallback); both font files are served with status 200 | AC-2 |
| V3 | After V1 | Read the computed styles | The tokens have the relayed values (orange, off-white, graphite, light grey, blue, radii 32 and 999); text on orange buttons is graphite; no text element has an orange colour; the focus ring is blue and 3 px | AC-1 |
| V4 | Per frame below | Capture a full-page screenshot at 1440 and at 1024 and tick the checklist (layout, tokens, chip, donut, bars, icon plus text, seeded names, real copy) | Frames: (1) vazio, fresh load; (2) carregando, send the scenario 1 message with the reply held; (3) READY, `cus-001`, scenarios A and B each with a capacity bar on a common scale and a "cabe / não cabe" label; (4) NOT_READY, `cus-002`, capacity topic inside the centre block; (5) UNSUPPORTED, `cus-005`, light-grey chip and referral notice, no donut, no scenarios; (6) erro de API, API stopped, graphite banner with the API URL; (7) tempo esgotado, reply held beyond 60 s, "A API demorou demais para responder."; (8) acesso negado, `mgr-002` on `cus-001`, the 403 view with the RF-11 copy and no data; (9) depuração, toggle on after (3), pill-row timeline with an orange bar for `llm.call` and graphite for the rest. Extras: income conflict `cus-003` with a "bloqueante" conflict, stale balance `cus-004` with the refresh blocker. At 1440 the grid is 360 / fluid / 400 with debug as a footer; at 1024 it is 300 / fluid with scenarios on the full row below | AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9, AC-10, AC-11, AC-14 |
| V5 | Every frame of V4 | Measure the contrast of every visible text against its background | Every pair is at least 4.5:1; the muted text is readable on the off-white panels | AC-1 |
| V6 | Frames of V4 | Read the bounding boxes and the document width | At 1440 three columns and a footer; at 1024 two columns, scenarios full width below; the document is not wider than the window at either size | AC-3, AC-4 |
| V7 | Frames of V4 | Look at every state indicator (chip, rule pill, badge, banner, conflict, hypothesis) | Each has an icon and a text label; none is distinguished by colour alone | AC-5, AC-12 |
| V8 | Fresh load | Operate the whole flow with the keyboard only (Tab, Shift+Tab, Enter, Space) | Every control shows the 3 px blue focus ring and is reachable; results and errors are still announced in the polite live region | AC-12 |
| V9 | All frames | Compare every visible name, rule name, event name, timeout text and conflict kind with the seed and the copy file; read the console | Only seeded names, R1..R5, real event names, the 60 s timeout text and a blocking income conflict appear; zero console errors | AC-13, AC-10 |

Also check beyond the happy path: a scenario list with one scenario and one with the longest installment (the common scale keeps the mark inside the bar); capacity equal to zero (no bar, badge remains); a run whose events have `duration_ms = null`; a very long customer name in the avatar; reload with the font blocked (fallback stack, no layout break); the empty state of every panel at 1024.

**Hand-off tests (RF-13 is the consumer of RF-11 and, through it, of RF-09).** The PRD has no cross-feature criteria section; the hand-off is "the data RF-11 already receives drives the new visuals", proven without mocking the contract: `web/src/lib/visuals.test.ts::derives from the recorded fixtures` (feeds `scenario1_ready.json`, `scenario2_missing_capacity.json`, `scenario5_unsupported.json` and `debug_run.json`, which `api/tests/contracts/test_web_fixtures.py` validates against the real models), plus browser V4 against the real stack. Where RF-13 is the provider: none, no later feature consumes the visuals.

**Test data and fixtures.** The existing `web/src/test/fixtures/*.json`. No new fixture is required; edge cases are built in the tests from those fixtures.

**Not tested here:** pixel-level equality with the prototype (checklist only, no pixel diff); cross-browser rendering (Chromium only); mobile layout; a dark theme; readiness and simulation correctness (RF-03, RF-04, RF-08, RF-09); the 87 RF-11 tests are re-run, not rewritten.

## Expected gates (informational, applied by `gate-approver`)

- `schema`: not fired (no migration).
- `security`: expected to fire on the paths `web/src/**`, `web/index.html` and `web/public/fonts/**`, and on `web/Dockerfile` only if it changes (not expected). Never autonomous: the approver prepares the dossier (no `dangerouslySetInnerHTML`, text-only rendering kept, no external request, no secret in the bundle, storage unchanged, ADR-008 and the 403 view rendering no data, the clipboard write limited to the trace id) and the owner adds the approval line by hand.
- `dependencies`: not fired (`web/package.json` and `web/package-lock.json` do not change; the fonts are static files, not packages).
- `adr`: ADR-017 is autonomous under the owner's rule; it extends nothing and supersedes nothing.
