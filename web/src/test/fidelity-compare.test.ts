// @vitest-environment node
// Tolerance rules of the fidelity comparator on synthetic measurements (offline, no browser).
import { describe, expect, it } from "vitest";
import { compareRow, compareValue, scanRawCodes, type AllowEntry, type MapRow, type Rec } from "../../../scripts/fidelity/compare-lib.mjs";

const rec = (cs: Record<string, unknown>, extra: Record<string, unknown> = {}): Rec => ({ found: true, width: 100, height: 48, cs, ...extra });
const row = (props: Record<string, string>): MapRow => ({ id: "T-01", group: "F", frames: ["ready"], p: { css: "a" }, w: { css: "b" }, props });

describe("fidelity comparator", () => {
  it("applies each tolerance kind", () => {
    expect(compareValue("exact", 15, 15).ok).toBe(true);
    expect(compareValue("exact", "rgb", "rgb2").ok).toBe(false);
    expect(compareValue("ls", -0.88, -0.9).ok).toBe(true);
    expect(compareValue("ls", -0.88, -0.44).ok).toBe(false);
    expect(compareValue("fixed", 48, 48.9).ok).toBe(true);
    expect(compareValue("fixed", 48, 50).ok).toBe(false);
    expect(compareValue("grid", [360, 552, 400], [360, 552.5, 400.4]).ok).toBe(true);
    expect(compareValue("grid", [360, 552, 400], [360, 584, 400]).ok).toBe(false);
    expect(compareValue("text", 200, 215).ok).toBe(true);
    expect(compareValue("text", 200, 220).ok).toBe(false);
    expect(compareValue("order", 12, 12.5).ok).toBe(true);
    expect(compareValue("order", 12, 14).ok).toBe(false);
    // pill rule: both corners at least half the height count as equal, otherwise within 1 px
    expect(compareValue("radius", [999, 999, 999, 999], [24, 24, 24, 24], { pHeight: 48, wHeight: 40 }).ok).toBe(true);
    expect(compareValue("radius", [999, 999, 999, 999], [8, 8, 8, 8], { pHeight: 48, wHeight: 48 }).ok).toBe(false);
    expect(compareValue("radius", [24, 24, 24, 6], [24, 24, 24, 6.5], { pHeight: 80, wHeight: 80 }).ok).toBe(true);
    expect(compareValue("present", null, null, { pFound: true, wFound: true }).ok).toBe(true);
    expect(compareValue("present", null, null, { pFound: true, wFound: false }).ok).toBe(false);
    // a value the prototype does not declare is skipped, a value the product lacks is a failure
    expect(compareValue("exact", null, 1.45).skipped).toBe(true);
    expect(compareValue("exact", 22.5, null).ok).toBe(false);
    expect(compareValue("nope", 1, 1).ok).toBe(false);
  });

  it("reports a missing element as a failure", () => {
    const missing = compareRow(row({ fontSize: "exact" }), rec({ fontSize: 15 }), { found: false });
    expect(missing.checks).toHaveLength(1);
    expect(missing.checks[0]).toMatchObject({ prop: "present", status: "fail" });
    const noProto = compareRow(row({ fontSize: "exact" }), undefined, rec({ fontSize: 15 }));
    expect(noProto.checks[0].status).toBe("fail");
    expect(compareRow(row({ fontSize: "exact" }), rec({ fontSize: 15 }), rec({ fontSize: 15 })).checks[0].status).toBe("pass");
  });

  it("an allow-list entry excuses only the properties it names", () => {
    const allow: AllowEntry[] = [{ id: "A-02", reason: "muted token", props: ["color"], expectP: "107,99,91,1", expectW: "90,82,75,1" }];
    const p = rec({ color: "107,99,91,1", fontSize: 13 });
    const w = rec({ color: "90,82,75,1", fontSize: 12 });
    const ok = compareRow(row({ color: "exact|A-02" }), p, w, allow);
    expect(ok.checks[0]).toMatchObject({ status: "allowed", allow: "A-02" });
    // the entry does not name fontSize
    const wrongProp = compareRow(row({ fontSize: "exact|A-02" }), p, w, allow);
    expect(wrongProp.checks[0].status).toBe("fail");
    // the entry names colour but the values are not the documented difference
    const wrongValue = compareRow(row({ color: "exact|A-02" }), p, rec({ color: "10,10,10,1" }), allow);
    expect(wrongValue.checks[0].status).toBe("fail");
    // an unknown id excuses nothing
    expect(compareRow(row({ color: "exact|A-99" }), p, w, allow).checks[0].status).toBe("fail");
  });

  it("scans raw codes and lets only the listed identifiers through", () => {
    const allowed = ["^(READY|NOT_READY)$"];
    expect(scanRawCodes("Pronto READY e NOT_READY", allowed)).toEqual([]);
    expect(scanRawCodes("objetivo REDUCE_INSTALLMENT, balance:ctr-001, conditions_version, (PASS)", allowed).sort()).toEqual(
      ["(PASS)", "REDUCE_INSTALLMENT", "balance:ctr-001", "conditions_version"].sort(),
    );
    expect(scanRawCodes("Dado ausente", allowed)).toEqual([]);
  });
});
