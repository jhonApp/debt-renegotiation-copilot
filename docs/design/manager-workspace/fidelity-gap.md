# Manager Workspace: gap between the prototype and the product (2026-12-09)

Measured after RF-13 was merged (`main` at 2f12294). Prototype files: this folder. Product:
the `web` container of the local compose stack (port 5174), with the API answers replaced by the
repository fixtures (`web/src/test/fixtures/`) so no model is called.

## Method

1. The prototype was served over HTTP from this folder and driven with `playwright-cli`
   (headless Chrome): the nine tabs at 1440 and at 1024 (`Desktop 1440` and `Tablet 1024` buttons),
   full-page screenshots.
2. The product was driven with `playwright-cli` at 1440 and 1024. `POST /messages` was answered
   with `scenario1_ready` (READY), `scenario2_missing_capacity` (NOT_READY), `scenario5_unsupported`
   (UNSUPPORTED), `error_internal` (API error) and `scenario7_forbidden` (403). `GET /debug/*` was
   answered with `debug_run`, `debug_runs` and `debug_metrics`. Browser storage was cleared between
   frames.
3. The same elements were read with `getComputedStyle` in both pages (READY frame, 1440).
4. Side-by-side images were built (prototype left, product right). Three are kept in `fidelity/`.

The RF-13 verification did not do this: it checked tokens, contrast, columns and a few
geometry facts against the RF-13 spec, and compared screenshots only "by checklist".

## What was not exercised

Hypotheses and conflict cards (no fixture carries them), the 60 s timeout frame, the stale-balance
and income-conflict frames, any state other than Chrome at 1440 and 1024.

## Measured differences (READY, 1440)

| Element | Prototype | Product |
|---|---|---|
| Page behind the screen | taupe `#8A7B70`, with a white card 1440 px wide, radius 36 | white, full width, no card |
| Panel padding | 24 | 28 (top and sides), 24 (bottom) |
| Grid columns | `360px 552px 400px` inside the card (padding 40) | `360px 584px 400px` on the page (padding 24) |
| `h1` letter-spacing | -0.88 px (-0.02em) | -0.44 px |
| Last word of the `h1` | orange text | graphite text with an orange bar (deliberate, contrast; the bar looks like a strike across the bottom of the letters) |
| Kicker | 11 px, weight 400, `#6B635B` | 11 px, weight 600, `#5A524B` (colour deliberate, contrast) |
| Primary and secondary buttons | height 48, weight 600 (primary), border 2 px (secondary) | height 40, weight 500, border 1 px |
| Capacity bar | height 24, label "capacidade R$ 1.200,00" under the mark, bar under the price | height 14, no label, bar below "Encargos/Total" |
| Fact cards | 2 columns of 246 px, white, radius 24, value 30 px light italic, origin pill and orange "confirmado" pill, "Corrigir" as an outlined pill (13 px, height 32) | 1 column of 528 px, 1.5 px dark border, "FATO" badge, label and value inline in regular weight, "Corrigir" as an underlined link (15 px) |
| Scenario disclaimer | outlined pill with an info icon at the bottom of the panel (13 px) | white block at the top of the panel (15 px) |

## Differences seen on the screenshots (not measured)

- Header: selects are off-white pills of 48 px with upper-case labels and the client avatar inside
  the pill, with the client name; the product uses white outlined native selects, the avatar outside.
  The API status line has a dot and a check icon in the prototype and plain text in the product.
  At 1024 the product header wraps unevenly.
- Conversation: the manager message is a bubble with an orange bottom edge and a "Gerente · msg-1"
  caption; the product shows "Você: ..." with no orange edge.
- Human review: the three options are white 48 px pills with an orange radio; the product uses a
  compact fieldset with a legend. The sentence with the blue sparkle is 15 px medium; the product
  shows 12 px.
- Readiness: the status chip is 56 px high, 24 px weight 600, with a white disc and the icon, and the
  donut (104 px) sits beside the chip; the product chip is smaller ("Pronto para simular (READY)")
  and the donut sits beside the rules. Rules are white pill rows "R1 Contrato identificado
  aprovada"; the product shows small lower-case descriptors with "(PASS)" and "(BLOCK)" and R5
  wraps.
- Section sub-headings (Regras, Pendências, Fatos, Hipóteses, Conflitos): upper case with a hairline in
  the prototype; bold headings in the product, so only "Tópicos de investigação" follows the pattern.
- Scenario card: header "CENÁRIO A" upper case with a "12 meses" pill, a "Parcela mensal" label above
  the price, the bar under the price, an orange chip for "cabe" and a grey chip for "não cabe",
  "Encargos" and "Total" under a hairline. The product shows a plain title, "Prazo: 12 meses",
  "Parcela" beside the price, "Encargos" and "Total" cramped above the bar, and two outlined
  badges with no colour difference.
- Pending items and topics (NOT_READY): cards "R2 · Saldo desatualizado" with a sentence and an
  orange disc, and pill rows with an orange action chip; the product shows a bullet with
  `MISSING_FIELD, R5` and a card with a "Usar pergunta" button.
- Failed rule: graphite disc with a cross and "falhou"; the product says "bloqueada (BLOCK)".
- Debug footer: a "▸ DEPURAÇÃO desligada" toggle with the disclaimer on the right; the product shows
  a checkbox and a sentence.
- 403: the prototype replaces the whole screen with a large "403", "Acesso negado" and a pill with the
  error code and trace id. The product keeps the other panels (empty) under a graphite banner.
  This is a decision to take, not a defect: RF-11 required "403 with no data".

## Raw values on screen

`REDUCE_INSTALLMENT`, `conditions_version: v1`, `balance:ctr-001`, `MISSING_FIELD, R5`, `(PASS)`,
`(BLOCK)`. The prototype shows "reduzir parcela", "Saldo do contrato ctr-001" and "falhou".
These can be mapped to pt-BR copy in `web/` without touching any contract.

## Deliberate differences already recorded (not gaps)

Orange is never text (the bar behind a graphite word instead); the muted text token is darker
(`#5A524B`); the dark top banner with the disclaimer and "Autenticação simulada (POC)" (RF-11);
names, scenario labels and amounts come from the API ("Cenario A" has no accent in the data); the
real 60 s timeout copy; the real 403 copy; "Enviar" is disabled while the message is empty and
"Nenhum" is the default review option (RF-11 behaviour).

## Why RF-13 passed anyway

The RF-13 spec was written without the prototype file (the spec-writer and implementer
subagents cannot use DesignSync) from a summary of tokens, radii and column widths, and states that
the visual comparison is by checklist with no pixel diff. The verification therefore proved
conformity to that checklist, not fidelity to the prototype.
