# ADR-007 — Money as int64 cents

Status: Accepted · Date: 2026-12-07

## Context
Installments, charges and totals must be exact and reproducible.

## Decision
All monetary values are integers in cents (`int64` in Go). No floating point anywhere in calculation or storage. Rule: `total = balance + charges`, `installment = total / term`. Rounding is explicit and tested; any remainder rule is defined in the RF-04 spec. Python transports amounts as integers (`int`), and formatting happens only in the UI.

Reference case: balance R$ 18.000, capacity R$ 1.200 → A: 12 months, charges R$ 1.800, installment R$ 1.650, total R$ 19.800, does not fit; B: 24 months, charges R$ 5.400, installment R$ 975, total R$ 23.400, fits.

## Alternatives
- `decimal`/`big.Decimal`: heavier, rounding still needs a rule.
- Floats: rejected.

## Consequences
- Contract tests assert integer JSON numbers for money.
- Logs never carry amounts, only booleans such as `fits_capacity` ([observability](../observability.md)).
