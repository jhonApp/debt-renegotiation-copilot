# ADR-017 — Design tokens in plain CSS, self-hosted Hanken Grotesk, and one geometry-only exception to "the UI does no financial calculation"

Status: Accepted · Date: 2026-12-09 · Extends: none · Supersedes: none

## Context
RF-13 restyles the Manager Workspace (RF-11) to the Claude Design prototype with no change to the API, the contracts, the rules or the behaviour (ADR-016 stays). The prototype brings a visual identity (orange action colour, warm off-white, graphite text, Hanken Grotesk) and four visuals derived from data the API already returns: a status chip, a rule donut, a capacity bar and timeline bars. Three questions need a recorded answer: how the tokens are kept, where the font comes from, and how the capacity bar relates to the rule that the UI does no financial calculation (RF-11 spec, section 1, built on ADR-007).

## Decision
- **Tokens in plain CSS.** The tokens (colour, type, radius, spacing, focus ring) are CSS custom properties in `web/src/styles/tokens.css`, consumed by plain stylesheets. No CSS modules, no Tailwind, no UI kit, no new npm package. The previous variable names are migrated, not duplicated.
- **Self-hosted font.** Hanken Grotesk (SIL OFL 1.1) is served from `web/public/fonts` as two variable `.woff2` files, roman and italic, weights 300 to 600, with `OFL.txt` next to them (the italic file is named `HankenGroteskItalic-Variable.woff2`, because the existing bundle secret scan flags the substring `sk-Italic-Variable`). The CSS declares `@font-face` with `font-display: swap` and a system fallback stack. The browser makes no request to a third-party host (no Google Fonts, no CDN, no npm font package).
- **Colour roles.** Orange `#FF6A13` is a fill only; text on it is graphite. Orange is never used as text colour. Blue is used only for the sparkle mark and the focus ring. Every text pair is at least 4.5:1 (WCAG AA); the muted text token is chosen by that test, not copied from the prototype.
- **Geometry-only exception (owner-accepted, 2026-12-09).** The capacity bar of RF-13 draws each scenario's `installment_cents` against `simulation.monthly_capacity_cents` on ONE scale shared by all scenarios of the response: `scale = max(all installment_cents, monthly_capacity_cents) x 1.2`. Each bar fills `installment_cents / scale` and the dark mark sits at `monthly_capacity_cents / scale`. This division is pure geometry (a width in percent): it is never rendered as a number, never stored, never compared to decide anything, and never used to say whether a scenario fits. "cabe / não cabe na capacidade" still comes only from `fits_capacity` (DP-01). This is an explicit exception to "the UI does no financial calculation" (ADR-007 keeps money as integer cents; the division is done on those integers and only the resulting percentage reaches CSS). Any other arithmetic on money stays forbidden.

## Alternatives
- CSS modules or Tailwind: more files or a new dependency, and a rewrite of every component for no visible gain.
- Google Fonts or an npm font package: a third-party request or a dependency, against the PRD (no external font request, no new dependency).
- A bar without a ratio (badge only): meets the rule literally but loses the one thing the prototype uses the bar for.
- A bar scaled to each scenario's own value: two bars would not be comparable.

## Consequences
- The bundle gains two font files (served by the existing nginx image, no Dockerfile change expected) and a licence file.
- The visual identity is tested by a headless browser script (tokens, font, contrast, nine frames at 1440 and 1024), not by pixel diff.
- A reviewer must not widen the exception: any new money arithmetic in `web/` needs its own ADR.
- Dark theme, brand assets and animations beyond the skeleton and spinner stay out of scope (PRD section 6).

## Note 2026-12-09 (RF-15)
- The consequence "tested by a headless browser script, not by pixel diff" is refined by RF-15: fidelity to the archived prototype is now proven numerically (computed style and boxes of corresponding elements, within stated tolerances and an explicit allow-list), not by a checklist. Pixel diff stays out of scope.
- The capacity label under the bar shows `simulation.monthly_capacity_cents` formatted as received, with no arithmetic. The geometry-only exception above is not widened: the only division is still the bar's percentage, never shown, stored or used to decide.
- Nothing is reversed or superseded.
