# RF-15 harness run notes

Run: 2026-12-09, `playwright-cli` headless Chromium, session `rf15-impl`. Prototype served with `python -m http.server 8123 --bind 127.0.0.1` from `docs/design/manager-workspace` (React 18.3.1 and Babel from unpkg, fonts from Google Fonts). Product: `VITE_API_BASE_URL=http://127.0.0.1:9 npm run build`, then `vite preview` on 127.0.0.1:5175 (5174 belongs to the owner's compose project and was never touched). The API is answered by `page.route` from `web/src/test/fixtures/*.json`; no database, API, model, key or compose project is used.

How to rerun (from the repository root, servers up, session open): `node scripts/fidelity/run.mjs all` (or `measure-prototype`, `measure-product`, `side-by-side`, `compare`, with `--frames a,b`, `--baseline`, `--session`, `--proto-port`, `--product-port`). The measuring scripts return JSON as the `playwright-cli run-code` result (run-code scripts cannot write files), and `run.mjs` stores it under `measurements/`.

Frames: the nine tabs at 1440 and 1024 plus `conflito` (prototype toggle on READY; product: stub with one blocking conflict), `digitando` (message typed, enabled "Enviar") and `cabecalho-1024` (longest seeded names; the free-manager row is measured after choosing "Outro"). The prototype runs at viewports 1600 and 1100 and the product at 1440 and 1024; every box is measured relative to the card.

Stubs derived at run time from `scenario1_ready` (not recorded fixtures, no new fixture file): two hypotheses (`["msg-1"]`, `["msg-1","doc-002"]`) in `ready`, and in `conflito` one blocking conflict on `declared_monthly_income` with sources `conversation:msg-1` and `mcp`.

The `timeout` frame uses `page.clock.install()` and `page.clock.runFor(60000)`, so the real 60 s abort path of the client runs without a real wait.

Notes on the method:
- The prototype runtime rewrites inline styles with a space after `:` and `;`, so the prototype selectors in the map use that form.
- Raw-code scan: text of every visible element of the product, grouped per element (React splits `(PASS)` into several text nodes); the debug footer is excluded because debug rows show real event data as text (A-12).
- Shots in `shots/` are the raw full-page captures; they are not committed. The side-by-side images are (prototype left, product right).

## Final run (phase 4)

- Report: `report.md` / `report.json`: 2265 pass, 72 allowed, 0 fail, 0 global fail. Allow-list entry A-07 was not needed (no glyph box is compared).
- Map adjustments made while fixing, all of selection and never of tolerance: D-02c (prototype nested span, nth 1), D-06d (the prototype blocks R2 in its own sample data; the product row selects its `.rule-BLOCK` disc), E-04c (compares the pill shape only: the prototype sample shows an unconfirmed fact where the API fixture has only confirmed ones, so the colour is a data difference, A-04), S-04a (prototype "Parcela mensal" label selector).
- Side-by-side images: `side-by-side/*.png` (prototype left, product right), all 12 frames at 1440 and 1024.

## Note 2026-12-09 (CI finding, PR #42)

The `stack` CI job builds the web image with `web/` as the Docker build context, so `scripts/` does not exist there. `npm run build` runs `tsc --noEmit`, and `web/src/test/fidelity-compare.test.ts` and `web/src/test/fidelity-map.test.ts` import `../../../scripts/fidelity/compare-lib.mjs`, which failed with TS2307. The `web` job passes because it checks out the whole repository. Fix: `web/tsconfig.json` now has an `exclude` for those two files only (every other file stays type-checked). They still run under vitest, which does not read the tsconfig `exclude`. Nothing under `web/src` or `scripts/fidelity` changed (security diff hash unchanged). Checked with a copy of `web/` alone (no `scripts/`, no `node_modules`): `npm ci` and `npm run build` exit 0.
