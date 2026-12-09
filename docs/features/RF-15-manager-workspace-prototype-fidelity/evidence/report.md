# Fidelity report

Frames measured: prototype 23, product 23. Map rows: 169.
Property checks: 2265 pass, 72 allowed, 0 fail. Global checks failing: 0.

## Rows per component

| Group | Map rows | Checks failing | Checks allowed |
|---|---|---|---|
| F | 35 | 0 | 24 |
| H | 21 | 0 | 6 |
| C | 9 | 0 | 6 |
| R | 10 | 0 | 6 |
| D | 20 | 0 | 4 |
| E | 26 | 0 | 10 |
| S | 18 | 0 | 6 |
| G | 10 | 0 | 8 |
| X | 20 | 0 | 2 |

## Allow-list entries used

- A-01: Orange is never text (ADR-017): the last word of the h1 and of the 403 title is graphite on an orange bar Used 4 time(s): H-04b/ready/1440/color; H-04b/ready/1024/color; X-01d/negado/1440/color; X-01d/negado/1024/color.
- A-02: Muted text is #5A524B instead of #6B635B: 4.5:1 contrast (ADR-017, RF-13 AC-1) Used 60 time(s): F-06a/vazio/1440/color; F-06a/vazio/1024/color; F-06a/ready/1440/color; F-06a/ready/1024/color; F-06b/ready/1440/color; F-06b/ready/1024/color; ....
- A-03 (informational, nothing to compare): Dark top banner with the disclaimer and 'Autenticação simulada (POC)' (RF-11 AC-1, ADR-008); it sits outside the card, so no row
- A-04 (informational, nothing to compare): Names, labels, amounts, event names, trace ids and every text from the API or the product copy come from the API; the prototype sample data is never copied; text content is not compared
- A-05 (informational, nothing to compare): Real copy of the 60 s timeout, of the 403 and of each error code (RF-11, RF-13); text content is not compared
- A-06: Enviar and Registrar are disabled while empty or without a run, and Registrar is enabled with Nenhum (RF-11 behaviour) Used 4 time(s): C-06b/vazio/1440/backgroundColor; C-06b/vazio/1024/backgroundColor; R-04/ready/1440/backgroundColor; R-04/ready/1024/backgroundColor.
- A-07: Inline SVG icons instead of Unicode glyphs: only the glyph box is compared, not the glyph Not used in this run.
- A-08 (informational, nothing to compare): Review options list the real scenarios plus Nenhum; with no scenario only Nenhum, disabled (RF-11, HumanReviewPanel.test.tsx); the number of option rows is not compared
- A-09 (informational, nothing to compare): Composer label reads 'Mensagem' (prototype 'Mensagem do gerente'): getByLabelText('Mensagem') is exact in the RF-11 tests; text content is not compared
- A-10: Topic rows hold title, description and question, so the row radius is 28 when it has a second line; the action chip reads 'Usar pergunta' Used 2 time(s): E-08a/notready/1440/borderRadius; E-08a/notready/1024/borderRadius.
- A-11 (informational, nothing to compare): Conflict source cards show no value and no 'não bloqueante' note; the 'bloqueante' tag shows when blocking is true (the API gives no value per source)
- A-12: Debug rows hold step, status, error and data as a second 12 px line and no Total sum is shown (RF-13 AC-9) Used 2 time(s): G-04a/debug/1440/height; G-04a/debug/1024/height.
- A-13 (informational, nothing to compare): The skeleton pulse is compared, not excused; prefers-reduced-motion turns it off (accessibility)
- A-14 (informational, nothing to compare): The sticky banner sits above the card; every box is measured from the card, so the card top is not compared

## Failures

None.

## Global checks (product frames)

All pass: no raw code, no orange text, no horizontal scroll, no third-party request.

Allow-list entries never used: A-07.

Result: PASS (0 unexplained difference(s)).
