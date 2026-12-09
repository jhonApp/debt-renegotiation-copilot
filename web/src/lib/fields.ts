import type { FactValue } from "../api/types";
import { objectiveLabel } from "./labels";
import { formatCents } from "./money";

export { fieldLabel } from "./labels";

const MONEY_FIELD = /capacity|income|balance|amount|cents|charges|installment/;

/** Money facts arrive as integer cents (ADR-007); everything else is shown as is. */
export function formatFactValue(field: string, value: FactValue): string {
  if (value === null) return "-";
  if (typeof value === "number" && MONEY_FIELD.test(field)) return formatCents(value);
  if (field === "renegotiation_objective" && typeof value === "string") return objectiveLabel(value);
  if (typeof value === "boolean") return value ? "sim" : "não";
  return String(value);
}
