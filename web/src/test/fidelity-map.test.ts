// @vitest-environment node
// Offline guard of the RF-15 fidelity harness map (no browser, no network): the shape of the correspondence
// rows and of the allow-list. The numeric comparison itself runs with `scripts/fidelity/run.mjs`.
import { describe, expect, it } from "vitest";
import { KINDS, parseSpec } from "../../../scripts/fidelity/compare-lib.mjs";
import { read } from "./readfile";

interface Selector {
  css: string;
}
interface Row {
  id: string;
  group: string;
  frames: string[];
  p: Selector | null;
  w: Selector | null;
  productOnly?: boolean;
  props: Record<string, string>;
}
interface Allow {
  id: string;
  reason: string;
  informational?: boolean;
}
const map = JSON.parse(read("../scripts/fidelity/fidelity-map.json")) as { frames: string[]; rows: Row[]; allow: Allow[] };

describe("fidelity map", () => {
  it("every row has both selectors, frames and a tolerance kind", () => {
    expect(map.rows.length).toBeGreaterThan(100);
    const ids = new Set<string>();
    for (const row of map.rows) {
      expect(ids.has(row.id), `duplicate row ${row.id}`).toBe(false);
      ids.add(row.id);
      expect(row.w?.css, `${row.id} has no product selector`).toBeTruthy();
      if (row.productOnly) expect(row.p).toBeNull();
      else expect(row.p?.css, `${row.id} has no prototype selector`).toBeTruthy();
      expect(row.frames.length, `${row.id} has no frame`).toBeGreaterThan(0);
      for (const frame of row.frames) expect(map.frames, `${row.id} uses unknown frame ${frame}`).toContain(frame);
      const props = Object.entries(row.props);
      expect(props.length, `${row.id} has no property`).toBeGreaterThan(0);
      for (const [prop, spec] of props) expect(KINDS, `${row.id}.${prop}`).toContain(parseSpec(spec).kind);
    }
    expect(new Set(map.rows.map((r) => r.group))).toEqual(new Set(["F", "H", "C", "R", "D", "E", "S", "G", "X"]));
  });

  it("every allow-list entry has a reason and is used", () => {
    const referenced = new Set<string>();
    for (const row of map.rows) for (const spec of Object.values(row.props)) {
      const { allow } = parseSpec(spec);
      if (allow) referenced.add(allow);
    }
    const ids = map.allow.map((a) => a.id);
    expect(ids).toEqual(Array.from({ length: 14 }, (_, i) => `A-${String(i + 1).padStart(2, "0")}`));
    for (const entry of map.allow) {
      expect(entry.reason.length, `${entry.id} has no reason`).toBeGreaterThan(10);
      // informational entries document a difference the harness never compares (text, banner, motion)
      if (!entry.informational) expect(referenced, `${entry.id} is not used by any row`).toContain(entry.id);
    }
    for (const id of referenced) expect(ids, `row refers to unknown ${id}`).toContain(id);
  });
});
