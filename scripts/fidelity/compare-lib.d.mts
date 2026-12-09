export const KINDS: string[];
export interface AllowEntry {
  id: string;
  reason: string;
  props?: string[];
  expectP?: unknown;
  expectW?: unknown;
  informational?: boolean;
}
export interface MapRow {
  id: string;
  group: string;
  frames: string[];
  widths?: number[];
  p: unknown;
  w: unknown;
  props: Record<string, string>;
}
export interface Rec {
  found: boolean;
  [key: string]: unknown;
}
export interface Check {
  prop: string;
  kind: string;
  status: "pass" | "fail" | "allowed";
  p?: unknown;
  w?: unknown;
  detail: string;
  allow?: string;
}
export function compareValue(
  kind: string,
  p: unknown,
  w: unknown,
  ctx?: { pFound?: boolean; wFound?: boolean; pHeight?: number; wHeight?: number },
): { ok: boolean; detail: string; skipped?: boolean };
export function parseSpec(spec: string): { kind: string; allow: string | null };
export function compareRow(row: MapRow, pRec: Rec | undefined, wRec: Rec | undefined, allowList?: AllowEntry[]): { checks: Check[] };
export function scanRawCodes(text: string, allowPatterns?: string[]): string[];
export function compareAll(map: unknown, protoSet: unknown, productSet: unknown): { id: string; group: string; frame: string; width: number; checks: Check[] }[];
export function summarize(results: unknown): {
  total: { pass: number; fail: number; allowed: number };
  groups: Record<string, { rows: number; fail: number; allowed: number }>;
  allowUsed: Record<string, string[]>;
  failures: unknown[];
};
