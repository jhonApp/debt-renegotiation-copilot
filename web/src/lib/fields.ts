import { copy } from "../copy/pt-BR";
import type { FactValue } from "../api/types";
import { formatCents } from "./money";

export function fieldLabel(field: string): string {
  return copy.fieldLabels[field] ?? field;
}

const MONEY_FIELD = /capacity|income|balance|amount|cents|charges|installment/;

/** Money facts arrive as integer cents (ADR-007); everything else is shown as is. */
export function formatFactValue(field: string, value: FactValue): string {
  if (value === null) return "-";
  if (typeof value === "number" && MONEY_FIELD.test(field)) return formatCents(value);
  if (typeof value === "boolean") return value ? "sim" : "não";
  return String(value);
}
