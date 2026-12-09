import { describe, expect, it } from "vitest";
import type { DebugRun } from "../api/types";
import { decision, fixture } from "../test/utils";
import {
  capacityFill,
  capacityMark,
  capacityScale,
  costOf,
  donutArcs,
  donutSegments,
  initials,
  timelineLayout,
  tokensOf,
} from "./visuals";

const events = () => (structuredClone(fixture("debug_run").body) as DebugRun).events;

describe("donut", () => {
  it("donut segments follow rule results", () => {
    const d = donutSegments(
      [
        { rule_id: "R1", result: "PASS" },
        { rule_id: "R2", result: "BLOCK" },
        { rule_id: "R3", result: "SKIPPED" },
        { rule_id: "R4", result: "PASS" },
      ],
      "NOT_READY",
    )!;
    expect(d.total).toBe(4);
    expect(d.passed).toBe(2);
    expect(d.segments.map((s) => s.result)).toEqual(["PASS", "BLOCK", "SKIPPED", "PASS"]);
    expect(d.segments.map((s) => s.ruleId)).toEqual(["R1", "R2", "R3", "R4"]);
    expect(d.segments[1].start).toBeCloseTo(0.25);
    expect(d.segments[1].length).toBeCloseTo(0.25);
  });

  it("donut arcs are contiguous by result", () => {
    const d = donutSegments(
      [
        { rule_id: "R1", result: "PASS" },
        { rule_id: "R2", result: "BLOCK" },
        { rule_id: "R3", result: "SKIPPED" },
        { rule_id: "R4", result: "PASS" },
      ],
      "NOT_READY",
    )!;
    const arcs = donutArcs(d.segments);
    expect(arcs.map((a) => a.result)).toEqual(["PASS", "PASS", "BLOCK", "SKIPPED"]);
    let cursor = 0;
    for (const a of arcs) {
      expect(a.start).toBeCloseTo(cursor);
      cursor += a.length;
    }
    expect(cursor).toBeCloseTo(1);
  });

  it("donut is omitted without rules", () => {
    expect(donutSegments([], "READY")).toBeNull();
    expect(donutSegments([{ rule_id: "R1", result: "SKIPPED" }], "UNSUPPORTED")).toBeNull();
  });
});

describe("capacity bar geometry", () => {
  const scenarios = [{ installment_cents: 165000 }, { installment_cents: 97500 }];

  it("capacity scale is shared by all scenarios", () => {
    expect(capacityScale(scenarios, 120000)).toBeCloseTo(165000 * 1.2);
    // capacity larger than every installment drives the scale
    expect(capacityScale(scenarios, 500000)).toBeCloseTo(500000 * 1.2);
    expect(capacityScale([], 1000)).toBeCloseTo(1200);
  });

  it("mark sits at capacity over scale", () => {
    const scale = capacityScale(scenarios, 120000)!;
    expect(capacityMark(120000, scale)).toBeCloseTo((120000 / 198000) * 100);
    expect(capacityFill(165000, scale)).toBeCloseTo(100 / 1.2);
    // the longest installment never leaves the bar
    for (const s of scenarios) expect(capacityFill(s.installment_cents, scale)).toBeLessThanOrEqual(100);
    expect(capacityMark(120000, scale)).toBeLessThanOrEqual(100);
  });

  it("no bar without positive capacity", () => {
    expect(capacityScale(scenarios, 0)).toBeNull();
    expect(capacityScale(scenarios, -5)).toBeNull();
    expect(capacityScale(scenarios, 1.5)).toBeNull();
    expect(capacityFill(0, 100)).toBe(0);
  });
});

describe("timeline", () => {
  it("timeline offsets and widths from ts and duration", () => {
    const bars = timelineLayout([
      { ts: "2026-12-08T10:00:01.000Z", duration_ms: 1000 }, // start 10:00:00
      { ts: "2026-12-08T10:00:03.000Z", duration_ms: 1000 }, // start 10:00:02
      { ts: "2026-12-08T10:00:04.000Z", duration_ms: 4000 }, // whole run
    ]);
    expect(bars[0].offsetPct).toBeCloseTo(0);
    expect(bars[0].widthPct).toBeCloseTo(25);
    expect(bars[1].offsetPct).toBeCloseTo(50);
    expect(bars[1].widthPct).toBeCloseTo(25);
    expect(bars[2].offsetPct).toBeCloseTo(0);
    expect(bars[2].widthPct).toBeCloseTo(100);
  });

  it("null duration is a tick", () => {
    const bars = timelineLayout([
      { ts: "2026-12-08T10:00:00.000Z", duration_ms: 1000 },
      { ts: "2026-12-08T10:00:00.500Z", duration_ms: null },
      { ts: "2026-12-08T10:00:01.000Z", duration_ms: 0 },
    ]);
    expect(bars[1].widthPct).toBe(2);
    expect(bars[2].widthPct).toBe(2);
    for (const b of bars) expect(b.offsetPct + b.widthPct).toBeLessThanOrEqual(100.0001);
  });

  it("falls back to stacked bars", () => {
    const zero = timelineLayout([
      { ts: "2026-12-08T10:00:00Z", duration_ms: 0 },
      { ts: "2026-12-08T10:00:00Z", duration_ms: 0 },
    ]);
    expect(zero).toHaveLength(2);
    const bad = timelineLayout([
      { ts: "not a date", duration_ms: 300 },
      { ts: "also not", duration_ms: 100 },
    ]);
    expect(bad[0].offsetPct).toBe(0);
    expect(bad[0].widthPct).toBeCloseTo(75);
    expect(bad[1].offsetPct).toBeCloseTo(75);
    expect(timelineLayout([])).toEqual([]);
  });

  it("reads tokens and cost only when they are numbers", () => {
    expect(tokensOf({ input_tokens: 325, output_tokens: 51 })).toBe(376);
    expect(tokensOf({ input_tokens: 325 })).toBeNull();
    expect(tokensOf(undefined)).toBeNull();
    expect(costOf({ cost_usd: null })).toBeNull();
    expect(costOf({ cost_usd: 0.002 })).toBe(0.002);
  });
});

describe("initials", () => {
  it("initials from seeded names", () => {
    expect(initials("Ana Exemplo Souza")).toBe("AS");
    expect(initials("Bruno Teste Lima")).toBe("BL");
    expect(initials("Elisa Ficticia Prado")).toBe("EP");
    expect(initials("Madonna")).toBe("M");
    expect(initials("  ")).toBe("");
    expect(initials("ana " + "x".repeat(300))).toBe("AX");
  });
});

describe("hand-off from the recorded fixtures", () => {
  it("derives from the recorded fixtures", () => {
    const ready = decision("scenario1_ready");
    const donut = donutSegments(ready.readiness.rules, ready.readiness.status)!;
    expect(donut.total).toBe(5);
    expect(donut.passed).toBe(5);
    const sim = ready.simulation!;
    const scale = capacityScale(sim.scenarios, sim.monthly_capacity_cents)!;
    expect(scale).toBeGreaterThan(0);
    const fills = sim.scenarios.map((s) => capacityFill(s.installment_cents, scale));
    expect(fills[0]).toBeGreaterThan(fills[1]); // bigger installment, longer bar
    // fits_capacity is not derived from geometry: the label still comes from the API
    expect(sim.scenarios.map((s) => s.fits_capacity)).toEqual([false, true]);

    const blocked = decision("scenario2_missing_capacity");
    expect(donutSegments(blocked.readiness.rules, blocked.readiness.status)!.passed).toBe(4);
    const unsupported = decision("scenario5_unsupported");
    expect(donutSegments(unsupported.readiness.rules, unsupported.readiness.status)).toBeNull();

    const bars = timelineLayout(events());
    expect(bars).toHaveLength(events().length);
    for (const b of bars) {
      expect(b.offsetPct).toBeGreaterThanOrEqual(0);
      expect(b.offsetPct + b.widthPct).toBeLessThanOrEqual(100.0001);
    }
    const llm = events().find((e) => e.event === "llm.call")!;
    expect(tokensOf(llm.data)).toBe(376);
    expect(costOf(llm.data)).toBeNull();
  });
});
