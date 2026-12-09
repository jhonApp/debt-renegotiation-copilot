// Pure comparison rules of the fidelity harness (RF-15). No I/O: the comparator CLI and the offline vitest
// tests both import this file. A measurement is the record written by measure-*.js for one row, frame and width.

export const KINDS = ["exact", "ls", "fixed", "grid", "radius", "text", "order", "present"];

const num = (v) => typeof v === "number" && Number.isFinite(v);
const arr = (v) => (Array.isArray(v) ? v : [v]);
const near = (a, b, tol) => num(a) && num(b) && Math.abs(a - b) <= tol + 1e-9;

function sameValue(a, b) {
  if (Array.isArray(a) || Array.isArray(b)) {
    const x = arr(a);
    const y = arr(b);
    return x.length === y.length && x.every((v, i) => sameValue(v, y[i]));
  }
  if (num(a) && num(b)) return Math.abs(a - b) <= 0.01;
  return a === b;
}

/** Compares one property under one tolerance kind. Returns { ok, detail }. `ctx` carries heights for the pill rule. */
export function compareValue(kind, p, w, ctx = {}) {
  if (!KINDS.includes(kind)) return { ok: false, detail: `unknown tolerance kind ${kind}` };
  if (kind === "present") return { ok: !!ctx.pFound && !!ctx.wFound, detail: "element must exist on both sides" };
  if (p === null || p === undefined) return { ok: true, detail: "not declared by the prototype", skipped: true };
  if (w === null || w === undefined) return { ok: false, detail: "missing on the product" };
  switch (kind) {
    case "exact":
      return { ok: sameValue(p, w), detail: "equal" };
    case "ls":
      return { ok: arr(p).every((v, i) => near(v, arr(w)[i], 0.05)), detail: "within 0.05 px" };
    case "fixed":
    case "grid": {
      const x = arr(p);
      const y = arr(w);
      return { ok: x.length === y.length && x.every((v, i) => near(v, y[i], 1)), detail: "each within 1 px" };
    }
    case "radius": {
      const x = arr(p);
      const y = arr(w);
      if (x.length !== y.length) return { ok: false, detail: "corner count differs" };
      const ok = x.every((v, i) => near(v, y[i], 1) || (v >= (ctx.pHeight ?? Infinity) / 2 && y[i] >= (ctx.wHeight ?? Infinity) / 2));
      return { ok, detail: "within 1 px, or both pills" };
    }
    case "text": {
      const x = arr(p);
      const y = arr(w);
      const ok = x.length === y.length && x.every((v, i) => num(v) && num(y[i]) && Math.abs(v - y[i]) <= Math.abs(v) * 0.08 + 1e-9);
      return { ok, detail: "within 8%" };
    }
    case "order":
      return { ok: arr(p).every((v, i) => near(v, arr(w)[i], 1)), detail: "sibling gap within 1 px" };
  }
  return { ok: false, detail: "unreachable" };
}

/** "exact|A-02" -> { kind: "exact", allow: "A-02" } */
export function parseSpec(spec) {
  const [kind, allow] = String(spec).split("|");
  return { kind, allow: allow || null };
}

function allowCovers(entry, prop, p, w) {
  if (!entry) return { ok: false, why: "unknown allow-list id" };
  if (!entry.props || !entry.props.includes(prop)) return { ok: false, why: `${entry.id} does not name property ${prop}` };
  const sameJson = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  if (entry.expectP !== undefined && !sameJson(entry.expectP, p)) return { ok: false, why: `${entry.id} expects prototype ${JSON.stringify(entry.expectP)}` };
  if (entry.expectW !== undefined && !sameJson(entry.expectW, w)) return { ok: false, why: `${entry.id} expects product ${JSON.stringify(entry.expectW)}` };
  return { ok: true };
}

function propOf(rec, prop) {
  if (!rec || !rec.found) return undefined;
  if (prop === "width" || prop === "height" || prop === "x" || prop === "y" || prop === "gapNext" || prop === "count") return rec[prop];
  return rec.cs ? rec.cs[prop] : undefined;
}

/**
 * Compares one map row for one frame and width. `pRec` and `wRec` are the measured records (or undefined).
 * Returns { checks: [{ prop, kind, status: pass|fail|allowed, p, w, detail, allow }] }.
 */
export function compareRow(row, pRec, wRec, allowList = []) {
  const byId = Object.fromEntries(allowList.map((a) => [a.id, a]));
  const checks = [];
  const productOnly = row.p === null;
  const pFound = productOnly ? true : !!(pRec && pRec.found);
  const wFound = !!(wRec && wRec.found);
  const specs = Object.entries(row.props ?? {});
  if (!pFound || !wFound) {
    // a missing element is a failure of the row, never a skip; only a `present|A-xx` spec can excuse it
    const presentSpec = specs.find(([prop]) => prop === "present");
    const allow = presentSpec ? parseSpec(presentSpec[1]).allow : null;
    const missing = !pFound ? "prototype" : "product";
    if (allow && byId[allow] && byId[allow].props?.includes("present") && pFound !== wFound) {
      return { checks: [{ prop: "present", kind: "present", status: "allowed", detail: `missing on ${missing}`, allow }] };
    }
    return { checks: [{ prop: "present", kind: "present", status: "fail", detail: `element not found on the ${missing}` }] };
  }
  for (const [prop, spec] of specs) {
    const { kind, allow } = parseSpec(spec);
    const p = productOnly ? null : propOf(pRec, prop);
    const w = propOf(wRec, prop);
    const ctx = { pFound, wFound, pHeight: pRec?.height, wHeight: wRec?.height };
    const res = compareValue(kind, productOnly && kind !== "present" ? null : p, w, ctx);
    if (res.ok) {
      checks.push({ prop, kind, status: "pass", p, w, detail: res.skipped ? res.detail : "" });
      continue;
    }
    if (allow) {
      const cover = allowCovers(byId[allow], prop, p, w);
      if (cover.ok) {
        checks.push({ prop, kind, status: "allowed", p, w, allow, detail: res.detail });
        continue;
      }
      checks.push({ prop, kind, status: "fail", p, w, detail: `${res.detail}; allow-list not applied: ${cover.why}` });
      continue;
    }
    checks.push({ prop, kind, status: "fail", p, w, detail: `required: ${res.detail}` });
  }
  return { checks };
}

/** Raw codes that must not be visible (spec section 3, comparator). Returns the offending tokens. */
export function scanRawCodes(text, allowPatterns = []) {
  const allowed = allowPatterns.map((p) => new RegExp(p));
  const hits = new Set();
  const patterns = [/\b[A-Z]+_[A-Z_]+\b/g, /\bbalance:[\w-]+/g, /\bconditions_version\b/g, /\((?:PASS|BLOCK|SKIPPED)\)/g];
  for (const re of patterns) {
    for (const m of text.matchAll(re)) if (!allowed.some((a) => a.test(m[0]))) hits.add(m[0]);
  }
  return [...hits];
}

/** Applies the whole map to the measurements: sets[side][frame][width] = { rows } -> flat list of row results. */
export function compareAll(map, protoSet, productSet) {
  const results = [];
  for (const row of map.rows) {
    for (const frame of row.frames) {
      for (const width of row.widths ?? [1440, 1024]) {
        const key = `${frame}-${width}`;
        const pm = protoSet[key];
        const wm = productSet[key];
        if (!wm || (row.p !== null && !pm)) {
          results.push({ id: row.id, group: row.group, frame, width, checks: [{ prop: "frame", kind: "present", status: "fail", detail: `frame ${key} not measured` }] });
          continue;
        }
        const { checks } = compareRow(row, pm?.rows?.[row.id], wm.rows?.[row.id], map.allow);
        results.push({ id: row.id, group: row.group, frame, width, checks });
      }
    }
  }
  return results;
}

export function summarize(results) {
  const total = { pass: 0, fail: 0, allowed: 0 };
  const perGroup = {};
  const allowUsed = {};
  const failures = [];
  for (const r of results) {
    const g = (perGroup[r.group] ??= { rows: new Set(), fail: 0, allowed: 0 });
    g.rows.add(r.id);
    for (const c of r.checks) {
      total[c.status] += 1;
      if (c.status === "fail") {
        g.fail += 1;
        failures.push({ id: r.id, frame: r.frame, width: r.width, ...c });
      }
      if (c.status === "allowed") {
        g.allowed += 1;
        (allowUsed[c.allow] ??= []).push(`${r.id}/${r.frame}/${r.width}/${c.prop}`);
      }
    }
  }
  const groups = Object.fromEntries(Object.entries(perGroup).map(([k, v]) => [k, { rows: v.rows.size, fail: v.fail, allowed: v.allowed }]));
  return { total, groups, allowUsed, failures };
}
