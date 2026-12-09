# Fidelity report (baseline, before any fix)

Frames measured: prototype 23, product 23. Map rows: 169.
Property checks: 433 pass, 6 allowed, 776 fail. Global checks failing: 10.

## Rows per component

| Group | Map rows | Checks failing | Checks allowed |
|---|---|---|---|
| F | 35 | 190 | 0 |
| H | 21 | 84 | 2 |
| C | 9 | 76 | 4 |
| R | 10 | 34 | 0 |
| D | 20 | 126 | 0 |
| E | 26 | 84 | 0 |
| S | 18 | 82 | 0 |
| G | 10 | 30 | 0 |
| X | 20 | 70 | 0 |

## Allow-list entries used

- A-01: Orange is never text (ADR-017): the last word of the h1 and of the 403 title is graphite on an orange bar Used 2 time(s): H-04b/ready/1440/color; H-04b/ready/1024/color.
- A-02: Muted text is #5A524B instead of #6B635B: 4.5:1 contrast (ADR-017, RF-13 AC-1) Used 2 time(s): C-06a/vazio/1440/color; C-06a/vazio/1024/color.
- A-03 (informational, nothing to compare): Dark top banner with the disclaimer and 'Autenticação simulada (POC)' (RF-11 AC-1, ADR-008); it sits outside the card, so no row
- A-04 (informational, nothing to compare): Names, labels, amounts, event names, trace ids and every text from the API or the product copy come from the API; the prototype sample data is never copied; text content is not compared
- A-05 (informational, nothing to compare): Real copy of the 60 s timeout, of the 403 and of each error code (RF-11, RF-13); text content is not compared
- A-06: Enviar and Registrar are disabled while empty or without a run, and Registrar is enabled with Nenhum (RF-11 behaviour) Used 2 time(s): C-06b/vazio/1440/backgroundColor; C-06b/vazio/1024/backgroundColor.
- A-07: Inline SVG icons instead of Unicode glyphs: only the glyph box is compared, not the glyph Not used in this run.
- A-08 (informational, nothing to compare): Review options list the real scenarios plus Nenhum; with no scenario only Nenhum, disabled (RF-11, HumanReviewPanel.test.tsx); the number of option rows is not compared
- A-09 (informational, nothing to compare): Composer label reads 'Mensagem' (prototype 'Mensagem do gerente'): getByLabelText('Mensagem') is exact in the RF-11 tests; text content is not compared
- A-10: Topic rows hold title, description and question, so the row radius is 28 when it has a second line; the action chip reads 'Usar pergunta' Not used in this run.
- A-11 (informational, nothing to compare): Conflict source cards show no value and no 'não bloqueante' note; the 'bloqueante' tag shows when blocking is true (the API gives no value per source)
- A-12: Debug rows hold step, status, error and data as a second 12 px line and no Total sum is shown (RF-13 AC-9) Not used in this run.
- A-13 (informational, nothing to compare): The skeleton pulse is compared, not excused; prefers-reduced-motion turns it off (accessibility)
- A-14 (informational, nothing to compare): The sticky banner sits above the card; every box is measured from the card, so the card top is not compared

## Failures

| Row | Frame | Width | Property | Prototype | Product | Rule | Detail |
|---|---|---|---|---|---|---|---|
| F-01 | vazio | 1440 | backgroundColor | 138,123,112,1 | 255,255,255,1 | exact | required: equal |
| F-01 | vazio | 1024 | backgroundColor | 138,123,112,1 | 255,255,255,1 | exact | required: equal |
| F-01 | ready | 1440 | backgroundColor | 138,123,112,1 | 255,255,255,1 | exact | required: equal |
| F-01 | ready | 1024 | backgroundColor | 138,123,112,1 | 255,255,255,1 | exact | required: equal |
| F-02 | vazio | 1440 | present | - | - | present | element not found on the product |
| F-02 | vazio | 1024 | present | - | - | present | element not found on the product |
| F-02 | ready | 1440 | present | - | - | present | element not found on the product |
| F-02 | ready | 1024 | present | - | - | present | element not found on the product |
| F-03 | vazio | 1440 | gridTemplateColumns | [360, 552, 400] | [360, 584, 400] | grid | required: each within 1 px |
| F-03 | vazio | 1024 | gridTemplateColumns | [300, 620] | [300, 652] | grid | required: each within 1 px |
| F-03 | ready | 1440 | gridTemplateColumns | [360, 552, 400] | [360, 584, 400] | grid | required: each within 1 px |
| F-03 | ready | 1024 | gridTemplateColumns | [300, 620] | [300, 652] | grid | required: each within 1 px |
| F-05a | vazio | 1440 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05a | vazio | 1440 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05a | vazio | 1440 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05a | vazio | 1440 | display | flex | block | exact | required: equal |
| F-05a | vazio | 1440 | flexDirection | column | row | exact | required: equal |
| F-05a | vazio | 1440 | rowGap | 16 | 0 | grid | required: each within 1 px |
| F-05a | vazio | 1024 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05a | vazio | 1024 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05a | vazio | 1024 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05a | vazio | 1024 | display | flex | block | exact | required: equal |
| F-05a | vazio | 1024 | flexDirection | column | row | exact | required: equal |
| F-05a | vazio | 1024 | rowGap | 16 | 0 | grid | required: each within 1 px |
| F-05a | ready | 1440 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05a | ready | 1440 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05a | ready | 1440 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05a | ready | 1440 | display | flex | block | exact | required: equal |
| F-05a | ready | 1440 | flexDirection | column | row | exact | required: equal |
| F-05a | ready | 1440 | rowGap | 16 | 0 | grid | required: each within 1 px |
| F-05a | ready | 1024 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05a | ready | 1024 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05a | ready | 1024 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05a | ready | 1024 | display | flex | block | exact | required: equal |
| F-05a | ready | 1024 | flexDirection | column | row | exact | required: equal |
| F-05a | ready | 1024 | rowGap | 16 | 0 | grid | required: each within 1 px |
| F-05b | vazio | 1440 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05b | vazio | 1440 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05b | vazio | 1440 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05b | vazio | 1440 | display | flex | block | exact | required: equal |
| F-05b | vazio | 1440 | flexDirection | column | row | exact | required: equal |
| F-05b | vazio | 1440 | rowGap | 16 | 0 | grid | required: each within 1 px |
| F-05b | vazio | 1024 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05b | vazio | 1024 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05b | vazio | 1024 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05b | vazio | 1024 | display | flex | block | exact | required: equal |
| F-05b | vazio | 1024 | flexDirection | column | row | exact | required: equal |
| F-05b | vazio | 1024 | rowGap | 16 | 0 | grid | required: each within 1 px |
| F-05b | ready | 1440 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05b | ready | 1440 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05b | ready | 1440 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05b | ready | 1440 | display | flex | block | exact | required: equal |
| F-05b | ready | 1440 | flexDirection | column | row | exact | required: equal |
| F-05b | ready | 1440 | rowGap | 16 | 0 | grid | required: each within 1 px |
| F-05b | ready | 1024 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05b | ready | 1024 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05b | ready | 1024 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05b | ready | 1024 | display | flex | block | exact | required: equal |
| F-05b | ready | 1024 | flexDirection | column | row | exact | required: equal |
| F-05b | ready | 1024 | rowGap | 16 | 0 | grid | required: each within 1 px |
| F-05c | vazio | 1440 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05c | vazio | 1440 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05c | vazio | 1440 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05c | vazio | 1440 | display | flex | block | exact | required: equal |
| F-05c | vazio | 1440 | flexDirection | column | row | exact | required: equal |
| F-05c | vazio | 1440 | rowGap | 20 | 0 | grid | required: each within 1 px |
| F-05c | vazio | 1024 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05c | vazio | 1024 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05c | vazio | 1024 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05c | vazio | 1024 | display | flex | block | exact | required: equal |
| F-05c | vazio | 1024 | flexDirection | column | row | exact | required: equal |
| F-05c | vazio | 1024 | rowGap | 20 | 0 | grid | required: each within 1 px |
| F-05c | ready | 1440 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05c | ready | 1440 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05c | ready | 1440 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05c | ready | 1440 | display | flex | block | exact | required: equal |
| F-05c | ready | 1440 | flexDirection | column | row | exact | required: equal |
| F-05c | ready | 1440 | rowGap | 20 | 0 | grid | required: each within 1 px |
| F-05c | ready | 1024 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05c | ready | 1024 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05c | ready | 1024 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05c | ready | 1024 | display | flex | block | exact | required: equal |
| F-05c | ready | 1024 | flexDirection | column | row | exact | required: equal |
| F-05c | ready | 1024 | rowGap | 20 | 0 | grid | required: each within 1 px |
| F-05d | vazio | 1440 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05d | vazio | 1440 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05d | vazio | 1440 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05d | vazio | 1440 | display | flex | block | exact | required: equal |
| F-05d | vazio | 1440 | flexDirection | column | row | exact | required: equal |
| F-05d | vazio | 1440 | rowGap | 20 | 0 | grid | required: each within 1 px |
| F-05d | vazio | 1024 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05d | vazio | 1024 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05d | vazio | 1024 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05d | vazio | 1024 | display | flex | block | exact | required: equal |
| F-05d | vazio | 1024 | flexDirection | column | row | exact | required: equal |
| F-05d | vazio | 1024 | rowGap | 20 | 0 | grid | required: each within 1 px |
| F-05d | ready | 1440 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05d | ready | 1440 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05d | ready | 1440 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05d | ready | 1440 | display | flex | block | exact | required: equal |
| F-05d | ready | 1440 | flexDirection | column | row | exact | required: equal |
| F-05d | ready | 1440 | rowGap | 20 | 0 | grid | required: each within 1 px |
| F-05d | ready | 1024 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05d | ready | 1024 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05d | ready | 1024 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05d | ready | 1024 | display | flex | block | exact | required: equal |
| F-05d | ready | 1024 | flexDirection | column | row | exact | required: equal |
| F-05d | ready | 1024 | rowGap | 20 | 0 | grid | required: each within 1 px |
| F-05e | ready | 1440 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05e | ready | 1440 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05e | ready | 1440 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05e | ready | 1440 | rowGap | 20 | 8 | grid | required: each within 1 px |
| F-05e | ready | 1024 | paddingTop | 24 | 28 | grid | required: each within 1 px |
| F-05e | ready | 1024 | paddingRight | 24 | 28 | grid | required: each within 1 px |
| F-05e | ready | 1024 | paddingLeft | 24 | 28 | grid | required: each within 1 px |
| F-05e | ready | 1024 | rowGap | 20 | 8 | grid | required: each within 1 px |
| F-06a | vazio | 1440 | present | - | - | present | element not found on the product |
| F-06a | vazio | 1024 | present | - | - | present | element not found on the product |
| F-06a | ready | 1440 | present | - | - | present | element not found on the product |
| F-06a | ready | 1024 | present | - | - | present | element not found on the product |
| F-06ar | vazio | 1440 | present | - | - | present | element not found on the product |
| F-06ar | vazio | 1024 | present | - | - | present | element not found on the product |
| F-06ar | ready | 1440 | present | - | - | present | element not found on the product |
| F-06ar | ready | 1024 | present | - | - | present | element not found on the product |
| F-06al | vazio | 1440 | present | - | - | present | element not found on the product |
| F-06al | vazio | 1024 | present | - | - | present | element not found on the product |
| F-06al | ready | 1440 | present | - | - | present | element not found on the product |
| F-06al | ready | 1024 | present | - | - | present | element not found on the product |
| F-06b | ready | 1440 | present | - | - | present | element not found on the product |
| F-06b | ready | 1024 | present | - | - | present | element not found on the product |
| F-06b | notready | 1440 | present | - | - | present | element not found on the product |
| F-06b | notready | 1024 | present | - | - | present | element not found on the product |
| F-06br | ready | 1440 | present | - | - | present | element not found on the product |
| F-06br | ready | 1024 | present | - | - | present | element not found on the product |
| F-06br | notready | 1440 | present | - | - | present | element not found on the product |
| F-06br | notready | 1024 | present | - | - | present | element not found on the product |
| F-06bl | ready | 1440 | present | - | - | present | element not found on the product |
| F-06bl | ready | 1024 | present | - | - | present | element not found on the product |
| F-06bl | notready | 1440 | present | - | - | present | element not found on the product |
| F-06bl | notready | 1024 | present | - | - | present | element not found on the product |
| F-06c | ready | 1440 | present | - | - | present | element not found on the product |
| F-06c | ready | 1024 | present | - | - | present | element not found on the product |
| F-06c | notready | 1440 | present | - | - | present | element not found on the product |
| F-06c | notready | 1024 | present | - | - | present | element not found on the product |
| F-06cr | ready | 1440 | present | - | - | present | element not found on the product |
| F-06cr | ready | 1024 | present | - | - | present | element not found on the product |
| F-06cr | notready | 1440 | present | - | - | present | element not found on the product |
| F-06cr | notready | 1024 | present | - | - | present | element not found on the product |
| F-06cl | ready | 1440 | present | - | - | present | element not found on the product |
| F-06cl | ready | 1024 | present | - | - | present | element not found on the product |
| F-06cl | notready | 1440 | present | - | - | present | element not found on the product |
| F-06cl | notready | 1024 | present | - | - | present | element not found on the product |
| F-06d | ready | 1440 | present | - | - | present | element not found on the product |
| F-06d | ready | 1024 | present | - | - | present | element not found on the product |
| F-06d | notready | 1440 | present | - | - | present | element not found on the product |
| F-06d | notready | 1024 | present | - | - | present | element not found on the product |
| F-06dr | ready | 1440 | present | - | - | present | element not found on the product |
| F-06dr | ready | 1024 | present | - | - | present | element not found on the product |
| F-06dr | notready | 1440 | present | - | - | present | element not found on the product |
| F-06dr | notready | 1024 | present | - | - | present | element not found on the product |
| F-06dl | ready | 1440 | present | - | - | present | element not found on the product |
| F-06dl | ready | 1024 | present | - | - | present | element not found on the product |
| F-06dl | notready | 1440 | present | - | - | present | element not found on the product |
| F-06dl | notready | 1024 | present | - | - | present | element not found on the product |
| F-06e | ready | 1440 | present | - | - | present | element not found on the product |
| F-06e | ready | 1024 | present | - | - | present | element not found on the product |
| F-06er | ready | 1440 | present | - | - | present | element not found on the product |
| F-06er | ready | 1024 | present | - | - | present | element not found on the product |
| F-06el | ready | 1440 | present | - | - | present | element not found on the product |
| F-06el | ready | 1024 | present | - | - | present | element not found on the product |
| F-06f | ready | 1440 | present | - | - | present | element not found on the product |
| F-06f | ready | 1024 | present | - | - | present | element not found on the product |
| F-06fr | ready | 1440 | present | - | - | present | element not found on the product |
| F-06fr | ready | 1024 | present | - | - | present | element not found on the product |
| F-06fl | ready | 1440 | present | - | - | present | element not found on the product |
| F-06fl | ready | 1024 | present | - | - | present | element not found on the product |
| F-06g | notready | 1440 | present | - | - | present | element not found on the product |
| F-06g | notready | 1024 | present | - | - | present | element not found on the product |
| F-06gr | notready | 1440 | present | - | - | present | element not found on the product |
| F-06gr | notready | 1024 | present | - | - | present | element not found on the product |
| F-06gl | notready | 1440 | present | - | - | present | element not found on the product |
| F-06gl | notready | 1024 | present | - | - | present | element not found on the product |
| F-06h | ready | 1440 | present | - | - | present | element not found on the product |
| F-06h | ready | 1024 | present | - | - | present | element not found on the product |
| F-06hr | ready | 1440 | present | - | - | present | element not found on the product |
| F-06hr | ready | 1024 | present | - | - | present | element not found on the product |
| F-06hl | ready | 1440 | present | - | - | present | element not found on the product |
| F-06hl | ready | 1024 | present | - | - | present | element not found on the product |
| F-07 | vazio | 1440 | present | - | - | present | element not found on the product |
| F-07 | vazio | 1024 | present | - | - | present | element not found on the product |
| H-01 | ready | 1440 | columnGap | 20 | 32 | grid | required: each within 1 px |
| H-01 | ready | 1440 | rowGap | 20 | 16 | grid | required: each within 1 px |
| H-01 | ready | 1440 | justifyContent | space-between | normal | exact | required: equal |
| H-01 | ready | 1440 | alignItems | flow-end | center | exact | required: equal |
| H-01 | ready | 1024 | columnGap | 20 | 32 | grid | required: each within 1 px |
| H-01 | ready | 1024 | rowGap | 20 | 16 | grid | required: each within 1 px |
| H-01 | ready | 1024 | justifyContent | space-between | normal | exact | required: equal |
| H-01 | ready | 1024 | alignItems | flow-end | center | exact | required: equal |
| H-01w | cabecalho-1024 | 1024 | height | 199 | 250.63 | text | required: within 8% |
| H-01w | cabecalho-1024 | 1024 | justifyContent | space-between | normal | exact | required: equal |
| H-02 | ready | 1440 | display | flex | block | exact | required: equal |
| H-02 | ready | 1440 | flexDirection | column | row | exact | required: equal |
| H-02 | ready | 1440 | rowGap | 10 | 0 | grid | required: each within 1 px |
| H-02 | ready | 1024 | display | flex | block | exact | required: equal |
| H-02 | ready | 1024 | flexDirection | column | row | exact | required: equal |
| H-02 | ready | 1024 | rowGap | 10 | 0 | grid | required: each within 1 px |
| H-03a | ready | 1440 | columnGap | 10 | 8 | grid | required: each within 1 px |
| H-03a | ready | 1024 | columnGap | 10 | 8 | grid | required: each within 1 px |
| H-03b | ready | 1440 | present | - | - | present | element not found on the product |
| H-03b | ready | 1024 | present | - | - | present | element not found on the product |
| H-03c | ready | 1440 | color | 43,63,255,1 | 90,82,75,1 | exact | required: equal |
| H-03c | ready | 1024 | color | 43,63,255,1 | 90,82,75,1 | exact | required: equal |
| H-04a | ready | 1440 | letterSpacing | -0.88 | -0.44 | ls | required: within 0.05 px |
| H-04a | ready | 1440 | lineHeight | 44 | 48.4 | exact | required: equal |
| H-04a | ready | 1024 | letterSpacing | -0.88 | -0.44 | ls | required: within 0.05 px |
| H-04a | ready | 1024 | lineHeight | 44 | 48.4 | exact | required: equal |
| H-05a | ready | 1440 | display | flex | block | exact | required: equal |
| H-05a | ready | 1440 | alignItems | center | normal | exact | required: equal |
| H-05a | ready | 1440 | columnGap | 8 | 0 | grid | required: each within 1 px |
| H-05a | ready | 1440 | fontSize | 14 | 13 | exact | required: equal |
| H-05a | ready | 1440 | color | 43,42,40,1 | 90,82,75,1 | exact | required: equal |
| H-05a | ready | 1024 | display | flex | block | exact | required: equal |
| H-05a | ready | 1024 | alignItems | center | normal | exact | required: equal |
| H-05a | ready | 1024 | columnGap | 8 | 0 | grid | required: each within 1 px |
| H-05a | ready | 1024 | fontSize | 14 | 13 | exact | required: equal |
| H-05a | ready | 1024 | color | 43,42,40,1 | 90,82,75,1 | exact | required: equal |
| H-05b | ready | 1440 | present | - | - | present | element not found on the product |
| H-05b | ready | 1024 | present | - | - | present | element not found on the product |
| H-05c | ready | 1440 | present | - | - | present | element not found on the product |
| H-05c | ready | 1024 | present | - | - | present | element not found on the product |
| H-05d | ready | 1440 | present | - | - | present | element not found on the product |
| H-05d | ready | 1024 | present | - | - | present | element not found on the product |
| H-06 | ready | 1440 | columnGap | 12 | 16 | grid | required: each within 1 px |
| H-06 | ready | 1440 | alignItems | center | end | exact | required: equal |
| H-06 | ready | 1024 | columnGap | 12 | 16 | grid | required: each within 1 px |
| H-06 | ready | 1024 | alignItems | center | end | exact | required: equal |
| H-07 | ready | 1440 | present | - | - | present | element not found on the product |
| H-07 | ready | 1024 | present | - | - | present | element not found on the product |
| H-08a | ready | 1440 | present | - | - | present | element not found on the product |
| H-08a | ready | 1024 | present | - | - | present | element not found on the product |
| H-08b | ready | 1440 | height | 44 | 48 | fixed | required: each within 1 px |
| H-08b | ready | 1440 | fontSize | 15 | 12 | exact | required: equal |
| H-08b | ready | 1440 | appearance | none | auto | exact | required: equal |
| H-08b | ready | 1440 | borderTopWidth | 0 | 1 | exact | required: equal |
| H-08b | ready | 1440 | backgroundColor | 0,0,0,0 | 255,255,255,1 | exact | required: equal |
| H-08b | ready | 1440 | minWidth | 150 | - | fixed | required: missing on the product |
| H-08b | ready | 1024 | height | 44 | 48 | fixed | required: each within 1 px |
| H-08b | ready | 1024 | fontSize | 15 | 12 | exact | required: equal |
| H-08b | ready | 1024 | appearance | none | auto | exact | required: equal |
| H-08b | ready | 1024 | borderTopWidth | 0 | 1 | exact | required: equal |
| H-08b | ready | 1024 | backgroundColor | 0,0,0,0 | 255,255,255,1 | exact | required: equal |
| H-08b | ready | 1024 | minWidth | 150 | - | fixed | required: missing on the product |
| H-09a | ready | 1440 | present | - | - | present | element not found on the product |
| H-09a | ready | 1024 | present | - | - | present | element not found on the product |
| H-09b | ready | 1440 | present | - | - | present | element not found on the product |
| H-09b | ready | 1024 | present | - | - | present | element not found on the product |
| H-10 | ready | 1440 | width | 40 | 52 | fixed | required: each within 1 px |
| H-10 | ready | 1440 | height | 40 | 52 | fixed | required: each within 1 px |
| H-10 | ready | 1440 | borderTopWidth | 3 | 0 | exact | required: equal |
| H-10 | ready | 1440 | borderTopColor | 255,106,19,1 | 43,42,40,1 | exact | required: equal |
| H-10 | ready | 1440 | fontSize | 13 | 16 | exact | required: equal |
| H-10 | ready | 1024 | width | 40 | 52 | fixed | required: each within 1 px |
| H-10 | ready | 1024 | height | 40 | 52 | fixed | required: each within 1 px |
| H-10 | ready | 1024 | borderTopWidth | 3 | 0 | exact | required: equal |
| H-10 | ready | 1024 | borderTopColor | 255,106,19,1 | 43,42,40,1 | exact | required: equal |
| H-10 | ready | 1024 | fontSize | 13 | 16 | exact | required: equal |
| H-11 | ready | 1440 | borderTopWidth | 2 | 1 | exact | required: equal |
| H-11 | ready | 1440 | paddingLeft | 22 | 20 | grid | required: each within 1 px |
| H-11 | ready | 1440 | paddingRight | 22 | 20 | grid | required: each within 1 px |
| H-11 | ready | 1440 | alignSelf | flow-end | auto | exact | required: equal |
| H-11 | ready | 1024 | borderTopWidth | 2 | 1 | exact | required: equal |
| H-11 | ready | 1024 | paddingLeft | 22 | 20 | grid | required: each within 1 px |
| H-11 | ready | 1024 | paddingRight | 22 | 20 | grid | required: each within 1 px |
| H-11 | ready | 1024 | alignSelf | flow-end | auto | exact | required: equal |
| C-01 | ready | 1440 | present | - | - | present | element not found on the product |
| C-01 | ready | 1024 | present | - | - | present | element not found on the product |
| C-02 | ready | 1440 | borderRadius | [24, 24, 24, 6] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| C-02 | ready | 1440 | borderBottomWidth | 3 | 0 | exact | required: equal |
| C-02 | ready | 1440 | borderBottomColor | 255,106,19,1 | 43,42,40,1 | exact | required: equal |
| C-02 | ready | 1440 | paddingTop | 14 | 10 | grid | required: each within 1 px |
| C-02 | ready | 1440 | paddingRight | 18 | 16 | grid | required: each within 1 px |
| C-02 | ready | 1440 | paddingBottom | 14 | 10 | grid | required: each within 1 px |
| C-02 | ready | 1440 | paddingLeft | 18 | 16 | grid | required: each within 1 px |
| C-02 | ready | 1440 | lineHeight | 22.5 | 21.75 | exact | required: equal |
| C-02 | ready | 1024 | borderRadius | [24, 24, 24, 6] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| C-02 | ready | 1024 | borderBottomWidth | 3 | 0 | exact | required: equal |
| C-02 | ready | 1024 | borderBottomColor | 255,106,19,1 | 43,42,40,1 | exact | required: equal |
| C-02 | ready | 1024 | paddingTop | 14 | 10 | grid | required: each within 1 px |
| C-02 | ready | 1024 | paddingRight | 18 | 16 | grid | required: each within 1 px |
| C-02 | ready | 1024 | paddingBottom | 14 | 10 | grid | required: each within 1 px |
| C-02 | ready | 1024 | paddingLeft | 18 | 16 | grid | required: each within 1 px |
| C-02 | ready | 1024 | lineHeight | 22.5 | 21.75 | exact | required: equal |
| C-03 | erro | 1440 | present | - | - | present | element not found on the product |
| C-03 | erro | 1024 | present | - | - | present | element not found on the product |
| C-05 | vazio | 1440 | borderTopColor | 140,130,121,1 | 43,42,40,1 | exact | required: equal |
| C-05 | vazio | 1440 | paddingTop | 14 | 10 | grid | required: each within 1 px |
| C-05 | vazio | 1440 | paddingBottom | 14 | 10 | grid | required: each within 1 px |
| C-05 | vazio | 1440 | lineHeight | 22.5 | 21.75 | exact | required: equal |
| C-05 | vazio | 1440 | resize | none | vertical | exact | required: equal |
| C-05 | vazio | 1024 | borderTopColor | 140,130,121,1 | 43,42,40,1 | exact | required: equal |
| C-05 | vazio | 1024 | paddingTop | 14 | 10 | grid | required: each within 1 px |
| C-05 | vazio | 1024 | paddingBottom | 14 | 10 | grid | required: each within 1 px |
| C-05 | vazio | 1024 | lineHeight | 22.5 | 21.75 | exact | required: equal |
| C-05 | vazio | 1024 | resize | none | vertical | exact | required: equal |
| C-05 | ready | 1440 | borderTopColor | 140,130,121,1 | 43,42,40,1 | exact | required: equal |
| C-05 | ready | 1440 | paddingTop | 14 | 10 | grid | required: each within 1 px |
| C-05 | ready | 1440 | paddingBottom | 14 | 10 | grid | required: each within 1 px |
| C-05 | ready | 1440 | lineHeight | 22.5 | 21.75 | exact | required: equal |
| C-05 | ready | 1440 | resize | none | vertical | exact | required: equal |
| C-05 | ready | 1024 | borderTopColor | 140,130,121,1 | 43,42,40,1 | exact | required: equal |
| C-05 | ready | 1024 | paddingTop | 14 | 10 | grid | required: each within 1 px |
| C-05 | ready | 1024 | paddingBottom | 14 | 10 | grid | required: each within 1 px |
| C-05 | ready | 1024 | lineHeight | 22.5 | 21.75 | exact | required: equal |
| C-05 | ready | 1024 | resize | none | vertical | exact | required: equal |
| C-06a | vazio | 1440 | fontSize | 13 | 12 | exact | required: equal |
| C-06a | vazio | 1024 | fontSize | 13 | 12 | exact | required: equal |
| C-06b | vazio | 1440 | height | 48 | 40 | fixed | required: each within 1 px |
| C-06b | vazio | 1440 | paddingTop | 0 | 6 | grid | required: each within 1 px |
| C-06b | vazio | 1440 | paddingRight | 26 | 20 | grid | required: each within 1 px |
| C-06b | vazio | 1440 | paddingBottom | 0 | 6 | grid | required: each within 1 px |
| C-06b | vazio | 1440 | paddingLeft | 26 | 20 | grid | required: each within 1 px |
| C-06b | vazio | 1440 | fontWeight | 600 | 500 | exact | required: equal |
| C-06b | vazio | 1440 | borderTopWidth | 0 | 1 | exact | required: equal |
| C-06b | vazio | 1024 | height | 48 | 40 | fixed | required: each within 1 px |
| C-06b | vazio | 1024 | paddingTop | 0 | 6 | grid | required: each within 1 px |
| C-06b | vazio | 1024 | paddingRight | 26 | 20 | grid | required: each within 1 px |
| C-06b | vazio | 1024 | paddingBottom | 0 | 6 | grid | required: each within 1 px |
| C-06b | vazio | 1024 | paddingLeft | 26 | 20 | grid | required: each within 1 px |
| C-06b | vazio | 1024 | fontWeight | 600 | 500 | exact | required: equal |
| C-06b | vazio | 1024 | borderTopWidth | 0 | 1 | exact | required: equal |
| C-06c | digitando | 1440 | height | 48 | 40 | fixed | required: each within 1 px |
| C-06c | digitando | 1440 | paddingTop | 0 | 6 | grid | required: each within 1 px |
| C-06c | digitando | 1440 | paddingRight | 26 | 20 | grid | required: each within 1 px |
| C-06c | digitando | 1440 | paddingBottom | 0 | 6 | grid | required: each within 1 px |
| C-06c | digitando | 1440 | paddingLeft | 26 | 20 | grid | required: each within 1 px |
| C-06c | digitando | 1440 | fontWeight | 600 | 500 | exact | required: equal |
| C-06c | digitando | 1440 | borderTopWidth | 0 | 1 | exact | required: equal |
| C-06c | digitando | 1024 | height | 48 | 40 | fixed | required: each within 1 px |
| C-06c | digitando | 1024 | paddingTop | 0 | 6 | grid | required: each within 1 px |
| C-06c | digitando | 1024 | paddingRight | 26 | 20 | grid | required: each within 1 px |
| C-06c | digitando | 1024 | paddingBottom | 0 | 6 | grid | required: each within 1 px |
| C-06c | digitando | 1024 | paddingLeft | 26 | 20 | grid | required: each within 1 px |
| C-06c | digitando | 1024 | fontWeight | 600 | 500 | exact | required: equal |
| C-06c | digitando | 1024 | borderTopWidth | 0 | 1 | exact | required: equal |
| C-07 | carregando | 1440 | width | 28.27 | 15.69 | fixed | required: each within 1 px |
| C-07 | carregando | 1440 | height | 28.27 | 15.69 | fixed | required: each within 1 px |
| C-07 | carregando | 1440 | animationDuration | 0.9s | 0.8s | exact | required: equal |
| C-07 | carregando | 1024 | width | 24.89 | 12.02 | fixed | required: each within 1 px |
| C-07 | carregando | 1024 | height | 24.89 | 12.02 | fixed | required: each within 1 px |
| C-07 | carregando | 1024 | animationDuration | 0.9s | 0.8s | exact | required: equal |
| R-01 | vazio | 1440 | present | - | - | present | element not found on the product |
| R-01 | vazio | 1024 | present | - | - | present | element not found on the product |
| R-01 | ready | 1440 | present | - | - | present | element not found on the product |
| R-01 | ready | 1024 | present | - | - | present | element not found on the product |
| R-02a | ready | 1440 | present | - | - | present | element not found on the product |
| R-02a | ready | 1024 | present | - | - | present | element not found on the product |
| R-02b | ready | 1440 | present | - | - | present | element not found on the product |
| R-02b | ready | 1024 | present | - | - | present | element not found on the product |
| R-02c | ready | 1440 | present | - | - | present | element not found on the product |
| R-02c | ready | 1024 | present | - | - | present | element not found on the product |
| R-02d | vazio | 1440 | present | - | - | present | element not found on the product |
| R-02d | vazio | 1024 | present | - | - | present | element not found on the product |
| R-02e | vazio | 1440 | present | - | - | present | element not found on the product |
| R-02e | vazio | 1024 | present | - | - | present | element not found on the product |
| R-03a | ready | 1440 | present | - | - | present | element not found on the product |
| R-03a | ready | 1024 | present | - | - | present | element not found on the product |
| R-03b | ready | 1440 | borderTopColor | 140,130,121,1 | 43,42,40,1 | exact | required: equal |
| R-03b | ready | 1440 | borderRadius | [20, 20, 20, 20] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| R-03b | ready | 1440 | paddingTop | 12 | 10 | grid | required: each within 1 px |
| R-03b | ready | 1440 | paddingRight | 16 | 18 | grid | required: each within 1 px |
| R-03b | ready | 1440 | paddingBottom | 12 | 10 | grid | required: each within 1 px |
| R-03b | ready | 1440 | paddingLeft | 16 | 18 | grid | required: each within 1 px |
| R-03b | ready | 1440 | resize | none | vertical | exact | required: equal |
| R-03b | ready | 1024 | borderTopColor | 140,130,121,1 | 43,42,40,1 | exact | required: equal |
| R-03b | ready | 1024 | borderRadius | [20, 20, 20, 20] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| R-03b | ready | 1024 | paddingTop | 12 | 10 | grid | required: each within 1 px |
| R-03b | ready | 1024 | paddingRight | 16 | 18 | grid | required: each within 1 px |
| R-03b | ready | 1024 | paddingBottom | 12 | 10 | grid | required: each within 1 px |
| R-03b | ready | 1024 | paddingLeft | 16 | 18 | grid | required: each within 1 px |
| R-03b | ready | 1024 | resize | none | vertical | exact | required: equal |
| R-04 | ready | 1440 | present | - | - | present | element not found on the product |
| R-04 | ready | 1024 | present | - | - | present | element not found on the product |
| R-05 | ready | 1440 | present | - | - | present | element not found on the product |
| R-05 | ready | 1024 | present | - | - | present | element not found on the product |
| D-01 | ready | 1440 | present | - | - | present | element not found on the product |
| D-01 | ready | 1024 | present | - | - | present | element not found on the product |
| D-01 | notready | 1440 | present | - | - | present | element not found on the product |
| D-01 | notready | 1024 | present | - | - | present | element not found on the product |
| D-01 | unsupported | 1440 | present | - | - | present | element not found on the product |
| D-01 | unsupported | 1024 | present | - | - | present | element not found on the product |
| D-02b | ready | 1440 | present | - | - | present | element not found on the product |
| D-02b | ready | 1024 | present | - | - | present | element not found on the product |
| D-02b | notready | 1440 | present | - | - | present | element not found on the product |
| D-02b | notready | 1024 | present | - | - | present | element not found on the product |
| D-02c | ready | 1440 | present | - | - | present | element not found on the product |
| D-02c | ready | 1024 | present | - | - | present | element not found on the product |
| D-02c | notready | 1440 | present | - | - | present | element not found on the product |
| D-02c | notready | 1024 | present | - | - | present | element not found on the product |
| D-02d | ready | 1440 | present | - | - | present | element not found on the product |
| D-02d | ready | 1024 | present | - | - | present | element not found on the product |
| D-02d | notready | 1440 | present | - | - | present | element not found on the product |
| D-02d | notready | 1024 | present | - | - | present | element not found on the product |
| D-03a | ready | 1440 | paddingLeft | 12 | 16 | grid | required: each within 1 px |
| D-03a | ready | 1440 | paddingRight | 26 | 24 | grid | required: each within 1 px |
| D-03a | ready | 1440 | columnGap | 10 | 12 | grid | required: each within 1 px |
| D-03a | ready | 1440 | fontSize | 24 | 17 | exact | required: equal |
| D-03a | ready | 1440 | letterSpacing | 0.96 | 0 | ls | required: within 0.05 px |
| D-03a | ready | 1440 | borderTopWidth | 0 | 2 | exact | required: equal |
| D-03a | ready | 1024 | paddingLeft | 12 | 16 | grid | required: each within 1 px |
| D-03a | ready | 1024 | paddingRight | 26 | 24 | grid | required: each within 1 px |
| D-03a | ready | 1024 | columnGap | 10 | 12 | grid | required: each within 1 px |
| D-03a | ready | 1024 | fontSize | 24 | 17 | exact | required: equal |
| D-03a | ready | 1024 | letterSpacing | 0.96 | 0 | ls | required: within 0.05 px |
| D-03a | ready | 1024 | borderTopWidth | 0 | 2 | exact | required: equal |
| D-03a | notready | 1440 | paddingLeft | 12 | 16 | grid | required: each within 1 px |
| D-03a | notready | 1440 | paddingRight | 26 | 24 | grid | required: each within 1 px |
| D-03a | notready | 1440 | columnGap | 10 | 12 | grid | required: each within 1 px |
| D-03a | notready | 1440 | fontSize | 24 | 17 | exact | required: equal |
| D-03a | notready | 1440 | letterSpacing | 0.96 | 0 | ls | required: within 0.05 px |
| D-03a | notready | 1440 | borderTopWidth | 0 | 2 | exact | required: equal |
| D-03a | notready | 1024 | paddingLeft | 12 | 16 | grid | required: each within 1 px |
| D-03a | notready | 1024 | paddingRight | 26 | 24 | grid | required: each within 1 px |
| D-03a | notready | 1024 | columnGap | 10 | 12 | grid | required: each within 1 px |
| D-03a | notready | 1024 | fontSize | 24 | 17 | exact | required: equal |
| D-03a | notready | 1024 | letterSpacing | 0.96 | 0 | ls | required: within 0.05 px |
| D-03a | notready | 1024 | borderTopWidth | 0 | 2 | exact | required: equal |
| D-03a | unsupported | 1440 | paddingLeft | 12 | 16 | grid | required: each within 1 px |
| D-03a | unsupported | 1440 | paddingRight | 26 | 24 | grid | required: each within 1 px |
| D-03a | unsupported | 1440 | columnGap | 10 | 12 | grid | required: each within 1 px |
| D-03a | unsupported | 1440 | fontSize | 24 | 17 | exact | required: equal |
| D-03a | unsupported | 1440 | letterSpacing | 0.96 | 0 | ls | required: within 0.05 px |
| D-03a | unsupported | 1440 | borderTopWidth | 0 | 2 | exact | required: equal |
| D-03a | unsupported | 1024 | paddingLeft | 12 | 16 | grid | required: each within 1 px |
| D-03a | unsupported | 1024 | paddingRight | 26 | 24 | grid | required: each within 1 px |
| D-03a | unsupported | 1024 | columnGap | 10 | 12 | grid | required: each within 1 px |
| D-03a | unsupported | 1024 | fontSize | 24 | 17 | exact | required: equal |
| D-03a | unsupported | 1024 | letterSpacing | 0.96 | 0 | ls | required: within 0.05 px |
| D-03a | unsupported | 1024 | borderTopWidth | 0 | 2 | exact | required: equal |
| D-03b | ready | 1440 | present | - | - | present | element not found on the product |
| D-03b | ready | 1024 | present | - | - | present | element not found on the product |
| D-03b | notready | 1440 | present | - | - | present | element not found on the product |
| D-03b | notready | 1024 | present | - | - | present | element not found on the product |
| D-03b | unsupported | 1440 | present | - | - | present | element not found on the product |
| D-03b | unsupported | 1024 | present | - | - | present | element not found on the product |
| D-05 | unsupported | 1440 | paddingTop | 18 | 12 | grid | required: each within 1 px |
| D-05 | unsupported | 1440 | paddingRight | 20 | 16 | grid | required: each within 1 px |
| D-05 | unsupported | 1440 | paddingBottom | 18 | 12 | grid | required: each within 1 px |
| D-05 | unsupported | 1440 | paddingLeft | 20 | 16 | grid | required: each within 1 px |
| D-05 | unsupported | 1440 | lineHeight | 22.5 | 21.75 | exact | required: equal |
| D-05 | unsupported | 1024 | paddingTop | 18 | 12 | grid | required: each within 1 px |
| D-05 | unsupported | 1024 | paddingRight | 20 | 16 | grid | required: each within 1 px |
| D-05 | unsupported | 1024 | paddingBottom | 18 | 12 | grid | required: each within 1 px |
| D-05 | unsupported | 1024 | paddingLeft | 20 | 16 | grid | required: each within 1 px |
| D-05 | unsupported | 1024 | lineHeight | 22.5 | 21.75 | exact | required: equal |
| D-06a | ready | 1440 | rowGap | 8 | 6 | grid | required: each within 1 px |
| D-06a | ready | 1024 | rowGap | 8 | 6 | grid | required: each within 1 px |
| D-06a | notready | 1440 | rowGap | 8 | 6 | grid | required: each within 1 px |
| D-06a | notready | 1024 | rowGap | 8 | 6 | grid | required: each within 1 px |
| D-06b | ready | 1440 | paddingTop | 6 | 4 | grid | required: each within 1 px |
| D-06b | ready | 1440 | paddingRight | 18 | 16 | grid | required: each within 1 px |
| D-06b | ready | 1440 | paddingBottom | 6 | 4 | grid | required: each within 1 px |
| D-06b | ready | 1440 | paddingLeft | 6 | 4 | grid | required: each within 1 px |
| D-06b | ready | 1440 | height | 44 | 40 | fixed | required: each within 1 px |
| D-06b | ready | 1024 | paddingTop | 6 | 4 | grid | required: each within 1 px |
| D-06b | ready | 1024 | paddingRight | 18 | 16 | grid | required: each within 1 px |
| D-06b | ready | 1024 | paddingBottom | 6 | 4 | grid | required: each within 1 px |
| D-06b | ready | 1024 | paddingLeft | 6 | 4 | grid | required: each within 1 px |
| D-06b | ready | 1024 | height | 44 | 40 | fixed | required: each within 1 px |
| D-06b | notready | 1440 | paddingTop | 6 | 4 | grid | required: each within 1 px |
| D-06b | notready | 1440 | paddingRight | 18 | 16 | grid | required: each within 1 px |
| D-06b | notready | 1440 | paddingBottom | 6 | 4 | grid | required: each within 1 px |
| D-06b | notready | 1440 | paddingLeft | 6 | 4 | grid | required: each within 1 px |
| D-06b | notready | 1440 | height | 44 | 40 | fixed | required: each within 1 px |
| D-06b | notready | 1024 | paddingTop | 6 | 4 | grid | required: each within 1 px |
| D-06b | notready | 1024 | paddingRight | 18 | 16 | grid | required: each within 1 px |
| D-06b | notready | 1024 | paddingBottom | 6 | 4 | grid | required: each within 1 px |
| D-06b | notready | 1024 | paddingLeft | 6 | 4 | grid | required: each within 1 px |
| D-06b | notready | 1024 | height | 44 | 40 | fixed | required: each within 1 px |
| D-06c | ready | 1440 | fontWeight | 700 | 400 | exact | required: equal |
| D-06c | ready | 1024 | fontWeight | 700 | 400 | exact | required: equal |
| D-06c | notready | 1440 | fontWeight | 700 | 400 | exact | required: equal |
| D-06c | notready | 1024 | fontWeight | 700 | 400 | exact | required: equal |
| D-06d | notready | 1440 | backgroundColor | 43,42,40,1 | 255,106,19,1 | exact | required: equal |
| D-06d | notready | 1440 | color | 255,255,255,1 | 43,42,40,1 | exact | required: equal |
| D-06d | notready | 1024 | backgroundColor | 43,42,40,1 | 255,106,19,1 | exact | required: equal |
| D-06d | notready | 1024 | color | 255,255,255,1 | 43,42,40,1 | exact | required: equal |
| D-06e | ready | 1440 | present | - | - | present | element not found on the product |
| D-06e | ready | 1024 | present | - | - | present | element not found on the product |
| D-06e | notready | 1440 | present | - | - | present | element not found on the product |
| D-06e | notready | 1024 | present | - | - | present | element not found on the product |
| D-06f | ready | 1440 | present | - | - | present | element not found on the product |
| D-06f | ready | 1024 | present | - | - | present | element not found on the product |
| D-06f | notready | 1440 | present | - | - | present | element not found on the product |
| D-06f | notready | 1024 | present | - | - | present | element not found on the product |
| D-06g | ready | 1440 | fontWeight | 400 | 500 | exact | required: equal |
| D-06g | ready | 1440 | color | 107,99,91,1 | 43,42,40,1 | exact | equal; allow-list not applied: A-02 expects product "90,82,75,1" |
| D-06g | ready | 1024 | fontWeight | 400 | 500 | exact | required: equal |
| D-06g | ready | 1024 | color | 107,99,91,1 | 43,42,40,1 | exact | equal; allow-list not applied: A-02 expects product "90,82,75,1" |
| D-06g | notready | 1440 | fontWeight | 400 | 500 | exact | required: equal |
| D-06g | notready | 1440 | color | 107,99,91,1 | 43,42,40,1 | exact | equal; allow-list not applied: A-02 expects product "90,82,75,1" |
| D-06g | notready | 1024 | fontWeight | 400 | 500 | exact | required: equal |
| D-06g | notready | 1024 | color | 107,99,91,1 | 43,42,40,1 | exact | equal; allow-list not applied: A-02 expects product "90,82,75,1" |
| D-07a | notready | 1440 | present | - | - | present | element not found on the product |
| D-07a | notready | 1024 | present | - | - | present | element not found on the product |
| D-07b | notready | 1440 | present | - | - | present | element not found on the product |
| D-07b | notready | 1024 | present | - | - | present | element not found on the product |
| D-07c | notready | 1440 | present | - | - | present | element not found on the product |
| D-07c | notready | 1024 | present | - | - | present | element not found on the product |
| D-08 | ready | 1440 | present | - | - | present | element not found on the product |
| D-08 | ready | 1024 | present | - | - | present | element not found on the product |
| E-01 | ready | 1440 | present | - | - | present | element not found on the product |
| E-01 | ready | 1024 | present | - | - | present | element not found on the product |
| E-01 | notready | 1440 | present | - | - | present | element not found on the product |
| E-01 | notready | 1024 | present | - | - | present | element not found on the product |
| E-02 | ready | 1440 | present | - | - | present | element not found on the product |
| E-02 | ready | 1024 | present | - | - | present | element not found on the product |
| E-02 | notready | 1440 | present | - | - | present | element not found on the product |
| E-02 | notready | 1024 | present | - | - | present | element not found on the product |
| E-02h | ready | 1440 | present | - | - | present | element not found on the product |
| E-02h | ready | 1024 | present | - | - | present | element not found on the product |
| E-03a | ready | 1440 | present | - | - | present | element not found on the product |
| E-03a | ready | 1024 | present | - | - | present | element not found on the product |
| E-03a | notready | 1440 | present | - | - | present | element not found on the product |
| E-03a | notready | 1024 | present | - | - | present | element not found on the product |
| E-03b | ready | 1440 | present | - | - | present | element not found on the product |
| E-03b | ready | 1024 | present | - | - | present | element not found on the product |
| E-03c | ready | 1440 | present | - | - | present | element not found on the product |
| E-03c | ready | 1024 | present | - | - | present | element not found on the product |
| E-04a | ready | 1440 | present | - | - | present | element not found on the product |
| E-04a | ready | 1024 | present | - | - | present | element not found on the product |
| E-04a | notready | 1440 | present | - | - | present | element not found on the product |
| E-04a | notready | 1024 | present | - | - | present | element not found on the product |
| E-04b | ready | 1440 | present | - | - | present | element not found on the product |
| E-04b | ready | 1024 | present | - | - | present | element not found on the product |
| E-04c | notready | 1440 | present | - | - | present | element not found on the product |
| E-04c | notready | 1024 | present | - | - | present | element not found on the product |
| E-04d | ready | 1440 | present | - | - | present | element not found on the product |
| E-04d | ready | 1024 | present | - | - | present | element not found on the product |
| E-04d | notready | 1440 | present | - | - | present | element not found on the product |
| E-04d | notready | 1024 | present | - | - | present | element not found on the product |
| E-05a | ready | 1440 | borderRadius | [28, 28, 28, 8] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| E-05a | ready | 1440 | borderBottomWidth | 3 | 5 | exact | required: equal |
| E-05a | ready | 1440 | paddingTop | 16 | 10 | grid | required: each within 1 px |
| E-05a | ready | 1440 | paddingRight | 20 | 16 | grid | required: each within 1 px |
| E-05a | ready | 1440 | paddingBottom | 16 | 10 | grid | required: each within 1 px |
| E-05a | ready | 1440 | paddingLeft | 20 | 16 | grid | required: each within 1 px |
| E-05a | ready | 1440 | rowGap | 12 | 0 | grid | required: each within 1 px |
| E-05a | ready | 1024 | borderRadius | [28, 28, 28, 8] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| E-05a | ready | 1024 | borderBottomWidth | 3 | 5 | exact | required: equal |
| E-05a | ready | 1024 | paddingTop | 16 | 10 | grid | required: each within 1 px |
| E-05a | ready | 1024 | paddingRight | 20 | 16 | grid | required: each within 1 px |
| E-05a | ready | 1024 | paddingBottom | 16 | 10 | grid | required: each within 1 px |
| E-05a | ready | 1024 | paddingLeft | 20 | 16 | grid | required: each within 1 px |
| E-05a | ready | 1024 | rowGap | 12 | 0 | grid | required: each within 1 px |
| E-05b | ready | 1440 | present | - | - | present | element not found on the product |
| E-05b | ready | 1024 | present | - | - | present | element not found on the product |
| E-05c | ready | 1440 | present | - | - | present | element not found on the product |
| E-05c | ready | 1024 | present | - | - | present | element not found on the product |
| E-05d | ready | 1440 | present | - | - | present | element not found on the product |
| E-05d | ready | 1024 | present | - | - | present | element not found on the product |
| E-05e | ready | 1440 | present | - | - | present | element not found on the product |
| E-05e | ready | 1024 | present | - | - | present | element not found on the product |
| E-06a | conflito | 1440 | borderRadius | [24, 24, 24, 24] | [0, 0, 0, 0] | radius | required: within 1 px, or both pills |
| E-06a | conflito | 1440 | borderTopWidth | 2 | 3 | exact | required: equal |
| E-06a | conflito | 1440 | paddingTop | 16 | 10 | grid | required: each within 1 px |
| E-06a | conflito | 1440 | paddingRight | 20 | 16 | grid | required: each within 1 px |
| E-06a | conflito | 1440 | paddingBottom | 16 | 10 | grid | required: each within 1 px |
| E-06a | conflito | 1440 | paddingLeft | 20 | 16 | grid | required: each within 1 px |
| E-06a | conflito | 1440 | rowGap | 10 | 0 | grid | required: each within 1 px |
| E-06a | conflito | 1024 | borderRadius | [24, 24, 24, 24] | [0, 0, 0, 0] | radius | required: within 1 px, or both pills |
| E-06a | conflito | 1024 | borderTopWidth | 2 | 3 | exact | required: equal |
| E-06a | conflito | 1024 | paddingTop | 16 | 10 | grid | required: each within 1 px |
| E-06a | conflito | 1024 | paddingRight | 20 | 16 | grid | required: each within 1 px |
| E-06a | conflito | 1024 | paddingBottom | 16 | 10 | grid | required: each within 1 px |
| E-06a | conflito | 1024 | paddingLeft | 20 | 16 | grid | required: each within 1 px |
| E-06a | conflito | 1024 | rowGap | 10 | 0 | grid | required: each within 1 px |
| E-06b | conflito | 1440 | present | - | - | present | element not found on the product |
| E-06b | conflito | 1024 | present | - | - | present | element not found on the product |
| E-06c | conflito | 1440 | present | - | - | present | element not found on the product |
| E-06c | conflito | 1024 | present | - | - | present | element not found on the product |
| E-06d | conflito | 1440 | present | - | - | present | element not found on the product |
| E-06d | conflito | 1024 | present | - | - | present | element not found on the product |
| E-06e | conflito | 1440 | present | - | - | present | element not found on the product |
| E-06e | conflito | 1024 | present | - | - | present | element not found on the product |
| E-06f | conflito | 1440 | present | - | - | present | element not found on the product |
| E-06f | conflito | 1024 | present | - | - | present | element not found on the product |
| E-07 | notready | 1440 | present | - | - | present | element not found on the product |
| E-07 | notready | 1024 | present | - | - | present | element not found on the product |
| E-08a | notready | 1440 | present | - | - | present | element not found on the product |
| E-08a | notready | 1024 | present | - | - | present | element not found on the product |
| E-08b | notready | 1440 | present | - | - | present | element not found on the product |
| E-08b | notready | 1024 | present | - | - | present | element not found on the product |
| E-08c | notready | 1440 | present | - | - | present | element not found on the product |
| E-08c | notready | 1024 | present | - | - | present | element not found on the product |
| S-01 | ready | 1440 | display | grid | flex | exact | required: equal |
| S-01 | ready | 1440 | gridTemplateColumns | [352] | - | grid | required: missing on the product |
| S-01 | ready | 1440 | columnGap | 16 | 8 | grid | required: each within 1 px |
| S-01 | ready | 1440 | rowGap | 16 | 8 | grid | required: each within 1 px |
| S-01 | ready | 1024 | display | grid | flex | exact | required: equal |
| S-01 | ready | 1024 | gridTemplateColumns | [440, 440] | - | grid | required: missing on the product |
| S-01 | ready | 1024 | columnGap | 16 | 8 | grid | required: each within 1 px |
| S-01 | ready | 1024 | rowGap | 16 | 8 | grid | required: each within 1 px |
| S-02 | ready | 1440 | borderRadius | [28, 28, 28, 28] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| S-02 | ready | 1440 | paddingRight | 22 | 24 | grid | required: each within 1 px |
| S-02 | ready | 1440 | paddingLeft | 22 | 24 | grid | required: each within 1 px |
| S-02 | ready | 1440 | rowGap | 14 | 4 | grid | required: each within 1 px |
| S-02 | ready | 1440 | display | flex | grid | exact | required: equal |
| S-02 | ready | 1440 | flexDirection | column | row | exact | required: equal |
| S-02 | ready | 1440 | width | 352 | 344 | grid | required: each within 1 px |
| S-02 | ready | 1024 | borderRadius | [28, 28, 28, 28] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| S-02 | ready | 1024 | paddingRight | 22 | 24 | grid | required: each within 1 px |
| S-02 | ready | 1024 | paddingLeft | 22 | 24 | grid | required: each within 1 px |
| S-02 | ready | 1024 | rowGap | 14 | 4 | grid | required: each within 1 px |
| S-02 | ready | 1024 | display | flex | grid | exact | required: equal |
| S-02 | ready | 1024 | flexDirection | column | row | exact | required: equal |
| S-02 | ready | 1024 | width | 440 | 920 | grid | required: each within 1 px |
| S-03a | ready | 1440 | present | - | - | present | element not found on the product |
| S-03a | ready | 1024 | present | - | - | present | element not found on the product |
| S-03b | ready | 1440 | present | - | - | present | element not found on the product |
| S-03b | ready | 1024 | present | - | - | present | element not found on the product |
| S-04a | ready | 1440 | present | - | - | present | element not found on the product |
| S-04a | ready | 1024 | present | - | - | present | element not found on the product |
| S-04b | ready | 1440 | present | - | - | present | element not found on the product |
| S-04b | ready | 1024 | present | - | - | present | element not found on the product |
| S-04c | ready | 1440 | present | - | - | present | element not found on the product |
| S-04c | ready | 1024 | present | - | - | present | element not found on the product |
| S-05a | ready | 1440 | height | 24 | 14 | fixed | required: each within 1 px |
| S-05a | ready | 1024 | height | 24 | 14 | fixed | required: each within 1 px |
| S-05b | ready | 1440 | height | 24 | 14 | fixed | required: each within 1 px |
| S-05b | ready | 1024 | height | 24 | 14 | fixed | required: each within 1 px |
| S-05c | ready | 1440 | height | 32 | 24 | fixed | required: each within 1 px |
| S-05c | ready | 1024 | height | 32 | 24 | fixed | required: each within 1 px |
| S-05d | ready | 1440 | present | - | - | present | element not found on the product |
| S-05d | ready | 1024 | present | - | - | present | element not found on the product |
| S-06a | ready | 1440 | paddingTop | 6 | 2 | grid | required: each within 1 px |
| S-06a | ready | 1440 | paddingRight | 14 | 12 | grid | required: each within 1 px |
| S-06a | ready | 1440 | paddingBottom | 6 | 2 | grid | required: each within 1 px |
| S-06a | ready | 1440 | paddingLeft | 14 | 12 | grid | required: each within 1 px |
| S-06a | ready | 1440 | fontSize | 14 | 12 | exact | required: equal |
| S-06a | ready | 1440 | borderTopWidth | 0 | 1 | exact | required: equal |
| S-06a | ready | 1440 | alignSelf | flow-start | auto | exact | required: equal |
| S-06a | ready | 1024 | paddingTop | 6 | 2 | grid | required: each within 1 px |
| S-06a | ready | 1024 | paddingRight | 14 | 12 | grid | required: each within 1 px |
| S-06a | ready | 1024 | paddingBottom | 6 | 2 | grid | required: each within 1 px |
| S-06a | ready | 1024 | paddingLeft | 14 | 12 | grid | required: each within 1 px |
| S-06a | ready | 1024 | fontSize | 14 | 12 | exact | required: equal |
| S-06a | ready | 1024 | borderTopWidth | 0 | 1 | exact | required: equal |
| S-06a | ready | 1024 | alignSelf | flow-start | auto | exact | required: equal |
| S-06b | ready | 1440 | backgroundColor | 255,106,19,1 | 255,255,255,1 | exact | required: equal |
| S-06b | ready | 1440 | paddingTop | 6 | 2 | grid | required: each within 1 px |
| S-06b | ready | 1440 | paddingRight | 14 | 12 | grid | required: each within 1 px |
| S-06b | ready | 1440 | paddingBottom | 6 | 2 | grid | required: each within 1 px |
| S-06b | ready | 1440 | paddingLeft | 14 | 12 | grid | required: each within 1 px |
| S-06b | ready | 1024 | backgroundColor | 255,106,19,1 | 255,255,255,1 | exact | required: equal |
| S-06b | ready | 1024 | paddingTop | 6 | 2 | grid | required: each within 1 px |
| S-06b | ready | 1024 | paddingRight | 14 | 12 | grid | required: each within 1 px |
| S-06b | ready | 1024 | paddingBottom | 6 | 2 | grid | required: each within 1 px |
| S-06b | ready | 1024 | paddingLeft | 14 | 12 | grid | required: each within 1 px |
| S-07a | ready | 1440 | present | - | - | present | element not found on the product |
| S-07a | ready | 1024 | present | - | - | present | element not found on the product |
| S-07b | ready | 1440 | present | - | - | present | element not found on the product |
| S-07b | ready | 1024 | present | - | - | present | element not found on the product |
| S-07c | ready | 1440 | present | - | - | present | element not found on the product |
| S-07c | ready | 1024 | present | - | - | present | element not found on the product |
| S-08 | ready | 1440 | present | - | - | present | element not found on the product |
| S-08 | ready | 1024 | present | - | - | present | element not found on the product |
| S-09 | ready | 1440 | borderTopWidth | 1 | 0 | exact | required: equal |
| S-09 | ready | 1440 | fontSize | 13 | 15 | exact | required: equal |
| S-09 | ready | 1440 | alignSelf | flow-start | auto | exact | required: equal |
| S-09 | ready | 1440 | columnGap | 8 | 0 | grid | required: each within 1 px |
| S-09 | ready | 1440 | backgroundColor | 0,0,0,0 | 255,255,255,1 | exact | required: equal |
| S-09 | ready | 1024 | borderTopWidth | 1 | 0 | exact | required: equal |
| S-09 | ready | 1024 | fontSize | 13 | 15 | exact | required: equal |
| S-09 | ready | 1024 | alignSelf | flow-start | auto | exact | required: equal |
| S-09 | ready | 1024 | columnGap | 8 | 0 | grid | required: each within 1 px |
| S-09 | ready | 1024 | backgroundColor | 0,0,0,0 | 255,255,255,1 | exact | required: equal |
| G-01 | ready | 1440 | present | - | - | present | element not found on the product |
| G-01 | ready | 1024 | present | - | - | present | element not found on the product |
| G-01 | debug | 1440 | present | - | - | present | element not found on the product |
| G-01 | debug | 1024 | present | - | - | present | element not found on the product |
| G-02a | ready | 1440 | present | - | - | present | element not found on the product |
| G-02a | ready | 1024 | present | - | - | present | element not found on the product |
| G-02a | debug | 1440 | present | - | - | present | element not found on the product |
| G-02a | debug | 1024 | present | - | - | present | element not found on the product |
| G-02b | ready | 1440 | present | - | - | present | element not found on the product |
| G-02b | ready | 1024 | present | - | - | present | element not found on the product |
| G-02b | debug | 1440 | present | - | - | present | element not found on the product |
| G-02b | debug | 1024 | present | - | - | present | element not found on the product |
| G-02c | ready | 1440 | present | - | - | present | element not found on the product |
| G-02c | ready | 1024 | present | - | - | present | element not found on the product |
| G-02c | debug | 1440 | present | - | - | present | element not found on the product |
| G-02c | debug | 1024 | present | - | - | present | element not found on the product |
| G-02d | ready | 1440 | present | - | - | present | element not found on the product |
| G-02d | ready | 1024 | present | - | - | present | element not found on the product |
| G-02d | debug | 1440 | present | - | - | present | element not found on the product |
| G-02d | debug | 1024 | present | - | - | present | element not found on the product |
| G-03 | debug | 1440 | present | - | - | present | element not found on the product |
| G-03 | debug | 1024 | present | - | - | present | element not found on the product |
| G-04a | debug | 1440 | present | - | - | present | element not found on the product |
| G-04a | debug | 1024 | present | - | - | present | element not found on the product |
| G-04b | debug | 1440 | present | - | - | present | element not found on the product |
| G-04b | debug | 1024 | present | - | - | present | element not found on the product |
| G-04c | debug | 1440 | height | 14 | 12 | fixed | required: each within 1 px |
| G-04c | debug | 1024 | height | 14 | 12 | fixed | required: each within 1 px |
| G-05 | debug | 1440 | present | - | - | present | element not found on the product |
| G-05 | debug | 1024 | present | - | - | present | element not found on the product |
| X-01a | negado | 1440 | present | - | - | present | element not found on the product |
| X-01a | negado | 1024 | present | - | - | present | element not found on the product |
| X-01b | negado | 1440 | letterSpacing | -4.8 | 0 | ls | required: within 0.05 px |
| X-01b | negado | 1440 | color | 43,42,40,1 | 217,214,210,1 | exact | required: equal |
| X-01b | negado | 1024 | letterSpacing | -4.8 | 0 | ls | required: within 0.05 px |
| X-01b | negado | 1024 | color | 43,42,40,1 | 217,214,210,1 | exact | required: equal |
| X-01c | negado | 1440 | present | - | - | present | element not found on the product |
| X-01c | negado | 1024 | present | - | - | present | element not found on the product |
| X-01d | negado | 1440 | present | - | - | present | element not found on the product |
| X-01d | negado | 1024 | present | - | - | present | element not found on the product |
| X-01e | negado | 1440 | present | - | - | present | element not found on the product |
| X-01e | negado | 1024 | present | - | - | present | element not found on the product |
| X-01f | negado | 1440 | present | - | - | present | element not found on the product |
| X-01f | negado | 1024 | present | - | - | present | element not found on the product |
| X-01g | negado | 1440 | count | 0 | 1 | exact | required: equal |
| X-01g | negado | 1024 | count | 0 | 1 | exact | required: equal |
| X-02a | erro | 1440 | borderRadius | [28, 28, 28, 28] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| X-02a | erro | 1440 | paddingTop | 18 | 16 | grid | required: each within 1 px |
| X-02a | erro | 1440 | paddingBottom | 18 | 16 | grid | required: each within 1 px |
| X-02a | erro | 1440 | flexWrap | wrap | nowrap | exact | required: equal |
| X-02a | erro | 1440 | justifyContent | space-between | normal | exact | required: equal |
| X-02a | erro | 1440 | columnGap | 16 | 24 | grid | required: each within 1 px |
| X-02a | erro | 1024 | borderRadius | [28, 28, 28, 28] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| X-02a | erro | 1024 | paddingTop | 18 | 16 | grid | required: each within 1 px |
| X-02a | erro | 1024 | paddingBottom | 18 | 16 | grid | required: each within 1 px |
| X-02a | erro | 1024 | flexWrap | wrap | nowrap | exact | required: equal |
| X-02a | erro | 1024 | justifyContent | space-between | normal | exact | required: equal |
| X-02a | erro | 1024 | columnGap | 16 | 24 | grid | required: each within 1 px |
| X-02a | timeout | 1440 | borderRadius | [28, 28, 28, 28] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| X-02a | timeout | 1440 | paddingTop | 18 | 16 | grid | required: each within 1 px |
| X-02a | timeout | 1440 | paddingBottom | 18 | 16 | grid | required: each within 1 px |
| X-02a | timeout | 1440 | flexWrap | wrap | nowrap | exact | required: equal |
| X-02a | timeout | 1440 | justifyContent | space-between | normal | exact | required: equal |
| X-02a | timeout | 1440 | columnGap | 16 | 24 | grid | required: each within 1 px |
| X-02a | timeout | 1024 | borderRadius | [28, 28, 28, 28] | [24, 24, 24, 24] | radius | required: within 1 px, or both pills |
| X-02a | timeout | 1024 | paddingTop | 18 | 16 | grid | required: each within 1 px |
| X-02a | timeout | 1024 | paddingBottom | 18 | 16 | grid | required: each within 1 px |
| X-02a | timeout | 1024 | flexWrap | wrap | nowrap | exact | required: equal |
| X-02a | timeout | 1024 | justifyContent | space-between | normal | exact | required: equal |
| X-02a | timeout | 1024 | columnGap | 16 | 24 | grid | required: each within 1 px |
| X-02b | erro | 1440 | present | - | - | present | element not found on the product |
| X-02b | erro | 1024 | present | - | - | present | element not found on the product |
| X-02b | timeout | 1440 | present | - | - | present | element not found on the product |
| X-02b | timeout | 1024 | present | - | - | present | element not found on the product |
| X-02c | erro | 1440 | present | - | - | present | element not found on the product |
| X-02c | erro | 1024 | present | - | - | present | element not found on the product |
| X-02c | timeout | 1440 | present | - | - | present | element not found on the product |
| X-02c | timeout | 1024 | present | - | - | present | element not found on the product |
| X-02d | erro | 1440 | present | - | - | present | element not found on the product |
| X-02d | erro | 1024 | present | - | - | present | element not found on the product |
| X-02d | timeout | 1440 | present | - | - | present | element not found on the product |
| X-02d | timeout | 1024 | present | - | - | present | element not found on the product |
| X-02e | erro | 1440 | present | - | - | present | element not found on the product |
| X-02e | erro | 1024 | present | - | - | present | element not found on the product |
| X-02f | erro | 1440 | present | - | - | present | element not found on the product |
| X-02f | erro | 1024 | present | - | - | present | element not found on the product |
| X-03a | carregando | 1440 | present | - | - | present | element not found on the product |
| X-03a | carregando | 1024 | present | - | - | present | element not found on the product |
| X-03b | carregando | 1440 | present | - | - | present | element not found on the product |
| X-03b | carregando | 1024 | present | - | - | present | element not found on the product |
| X-03c | carregando | 1440 | present | - | - | present | element not found on the product |
| X-03c | carregando | 1024 | present | - | - | present | element not found on the product |
| X-03d | carregando | 1440 | present | - | - | present | element not found on the product |
| X-03d | carregando | 1024 | present | - | - | present | element not found on the product |
| X-03e | carregando | 1440 | present | - | - | present | element not found on the product |
| X-03e | carregando | 1024 | present | - | - | present | element not found on the product |
| X-03f | carregando | 1440 | present | - | - | present | element not found on the product |
| X-03f | carregando | 1024 | present | - | - | present | element not found on the product |
| X-04 | vazio | 1440 | present | - | - | present | element not found on the product |
| X-04 | vazio | 1024 | present | - | - | present | element not found on the product |

## Global checks (product frames)

- conflito-1024: raw codes FAILED: REDUCE_INSTALLMENT, balance:ctr-001, conditions_version, (PASS)
- conflito-1440: raw codes FAILED: REDUCE_INSTALLMENT, balance:ctr-001, conditions_version, (PASS)
- debug-1024: raw codes FAILED: REDUCE_INSTALLMENT, balance:ctr-001, conditions_version, (PASS)
- debug-1440: raw codes FAILED: REDUCE_INSTALLMENT, balance:ctr-001, conditions_version, (PASS)
- notready-1024: raw codes FAILED: MISSING_FIELD, REDUCE_INSTALLMENT, balance:ctr-002, conditions_version, (PASS), (BLOCK)
- notready-1440: raw codes FAILED: MISSING_FIELD, REDUCE_INSTALLMENT, balance:ctr-002, conditions_version, (PASS), (BLOCK)
- ready-1024: raw codes FAILED: REDUCE_INSTALLMENT, balance:ctr-001, conditions_version, (PASS)
- ready-1440: raw codes FAILED: REDUCE_INSTALLMENT, balance:ctr-001, conditions_version, (PASS)
- unsupported-1024: raw codes FAILED: REDUCE_INSTALLMENT, balance:ctr-005, conditions_version
- unsupported-1440: raw codes FAILED: REDUCE_INSTALLMENT, balance:ctr-005, conditions_version

Allow-list entries never used: A-07, A-10, A-12.

Result: FAIL (786 unexplained difference(s)).
