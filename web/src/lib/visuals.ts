// Pure derivations for the RF-13 visuals (ADR-017). Inputs are data the API already returns; nothing here is
// stored, shown as a number or used to decide anything: the outputs are geometry for CSS and SVG only.
import type { DebugEvent, RuleOutcome, Scenario } from "../api/types";

export interface DonutSegment {
  ruleId: string;
  result: RuleOutcome["result"];
  /** Fraction of the circle where the segment starts and its length (0..1). */
  start: number;
  length: number;
}

export interface Donut {
  segments: DonutSegment[];
  passed: number;
  total: number;
}

/** One segment per rule, in the order received. `null` when there is nothing to draw. */
export function donutSegments(rules: RuleOutcome[], status?: string): Donut | null {
  if (rules.length === 0 || status === "UNSUPPORTED") return null;
  const total = rules.length;
  return {
    segments: rules.map((r, i) => ({ ruleId: r.rule_id, result: r.result, start: i / total, length: 1 / total })),
    passed: rules.filter((r) => r.result === "PASS").length,
    total,
  };
}

const ARC_ORDER: Record<string, number> = { PASS: 0, BLOCK: 1, SKIPPED: 2 };

/** The segments laid out contiguously by result (PASS, BLOCK, SKIPPED), each keeping its length: no gaps, one ring. */
export function donutArcs(segments: DonutSegment[]): DonutSegment[] {
  const ordered = segments
    .map((s, i) => ({ s, i }))
    .sort((a, b) => (ARC_ORDER[a.s.result] ?? 3) - (ARC_ORDER[b.s.result] ?? 3) || a.i - b.i)
    .map(({ s }) => s);
  let cursor = 0;
  return ordered.map((s) => {
    const arc = { ...s, start: cursor };
    cursor += s.length;
    return arc;
  });
}

const HEADROOM = 1.2;

function positiveSafe(n: number): boolean {
  return Number.isSafeInteger(n) && n > 0;
}

/** One scale for all scenarios of a response: max(all installments, capacity) x 1.2. `null` without a usable capacity. */
export function capacityScale(scenarios: Pick<Scenario, "installment_cents">[], capacityCents: number): number | null {
  if (!positiveSafe(capacityCents)) return null;
  let max = capacityCents;
  for (const s of scenarios) if (Number.isSafeInteger(s.installment_cents) && s.installment_cents > max) max = s.installment_cents;
  return max * HEADROOM;
}

/** Fill of one installment on the common scale, as a percentage for CSS (0..100). Geometry only. */
export function capacityFill(installmentCents: number, scale: number): number {
  if (!Number.isSafeInteger(installmentCents) || installmentCents <= 0 || !(scale > 0)) return 0;
  return Math.min(100, (installmentCents / scale) * 100);
}

/** Position of the capacity mark on the same scale, as a percentage for CSS (0..100). Geometry only. */
export function capacityMark(capacityCents: number, scale: number): number {
  if (!(scale > 0)) return 0;
  return Math.min(100, (capacityCents / scale) * 100);
}

export interface TimelineBar {
  /** Percentages of the total span, for CSS. */
  offsetPct: number;
  widthPct: number;
}

const MIN_WIDTH_PCT = 2;

/**
 * ADR-015: `ts` is the end of an event, so start = ts - duration_ms. A null duration is a tick at `ts`.
 * If the span is zero or a timestamp does not parse, the bars stack in order by cumulative duration.
 */
export function timelineLayout(events: Pick<DebugEvent, "ts" | "duration_ms">[]): TimelineBar[] {
  if (events.length === 0) return [];
  const spans = events.map((e) => {
    const end = Date.parse(e.ts);
    const d = typeof e.duration_ms === "number" && e.duration_ms > 0 ? e.duration_ms : 0;
    return { end, start: end - d, d, hasDuration: typeof e.duration_ms === "number" };
  });
  const parsed = spans.every((s) => Number.isFinite(s.end));
  const min = parsed ? Math.min(...spans.map((s) => s.start)) : 0;
  const max = parsed ? Math.max(...spans.map((s) => s.end)) : 0;
  const span = max - min;
  if (parsed && span > 0) {
    return spans.map((s) => {
      const width = Math.max(MIN_WIDTH_PCT, (s.d / span) * 100);
      const offset = Math.min(((s.start - min) / span) * 100, 100 - width);
      return { offsetPct: Math.max(0, offset), widthPct: width };
    });
  }
  // fallback: stack by cumulative duration
  const total = spans.reduce((acc, s) => acc + s.d, 0);
  let cursor = 0;
  return spans.map((s) => {
    const width = total > 0 ? Math.max(MIN_WIDTH_PCT, (s.d / total) * 100) : MIN_WIDTH_PCT;
    const offset = total > 0 ? (cursor / total) * 100 : 0;
    cursor += s.d;
    return { offsetPct: Math.min(offset, 100 - width), widthPct: width };
  });
}

/** Tokens text of an event: input + output tokens, only when both are numbers. */
export function tokensOf(data: Record<string, unknown> | undefined): number | null {
  const i = data?.input_tokens;
  const o = data?.output_tokens;
  return typeof i === "number" && typeof o === "number" ? i + o : null;
}

/** Cost as received (a number), else null. Shown as text, never summed. */
export function costOf(data: Record<string, unknown> | undefined): number | null {
  const c = data?.cost_usd;
  return typeof c === "number" ? c : null;
}

/** First and last word initials, upper case ("Ana Exemplo Souza" -> "AS"). */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return "";
  const first = Array.from(words[0])[0] ?? "";
  const last = words.length > 1 ? (Array.from(words[words.length - 1])[0] ?? "") : "";
  return (first + last).toLocaleUpperCase("pt-BR");
}
