// Pure pt-BR mappings of the codes the API returns (RF-15). Unknown values fall back to the raw text, never an error.
import { copy } from "../copy/pt-BR";

const BALANCE_PREFIX = "balance:";

/** `renegotiation_objective` values: "reduzir parcela" / "quitar mais rápido". */
export function objectiveLabel(value: string): string {
  return copy.labels.objectives[value] ?? value;
}

/** Fact field: known fields, `balance:<contract_id>` ("Saldo do contrato <id>"), else the raw field. */
export function fieldLabel(field: string): string {
  if (field.startsWith(BALANCE_PREFIX) && field.length > BALANCE_PREFIX.length) {
    return copy.labels.balanceOf(field.slice(BALANCE_PREFIX.length));
  }
  return copy.fieldLabels[field] ?? field;
}

/** Origin of a fact: "conversa" / "mcp". */
export function sourceLabel(source: string): string {
  return copy.labels.sources[source] ?? source;
}

/** Source of a conflict: `conversation:msg-1` becomes "conversa · msg-1"; `mcp` stays "mcp". */
export function conflictSourceLabel(source: string): string {
  const [kind, ...rest] = source.split(":");
  const name = copy.labels.sources[kind];
  if (name === undefined) return source;
  return rest.length > 0 ? `${name} · ${rest.join(":")}` : name;
}

export function ruleName(ruleId: string): string {
  return copy.readiness.ruleNames[ruleId] ?? ruleId;
}

export function ruleResultLabel(result: string): string {
  return copy.readiness.ruleResults[result] ?? result;
}

/** Title of a pending card: "Dado ausente", "Dado desatualizado", "Dado divergente", "Pendência". */
export function blockerTitle(type: string): string {
  return copy.labels.blockerTitles[type] ?? copy.labels.blockerTitles.UNKNOWN;
}

const TERM_SUFFIX = /\s*-\s*(\d+)\s*meses?\s*$/i;

/** Card name of a scenario: the label without its " - N meses" suffix, only when N equals `term_months`. */
export function scenarioName(label: string, termMonths: number): string {
  const match = TERM_SUFFIX.exec(label);
  if (match && Number(match[1]) === termMonths) return label.replace(TERM_SUFFIX, "").trim();
  return label;
}
