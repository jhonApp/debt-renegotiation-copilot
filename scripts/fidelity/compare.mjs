// Comparator of the fidelity harness: reads the measurements of both sides, applies the map, the tolerances and
// the allow-list, scans the product text for raw codes and writes report.md and report.json.
// Exit code is non-zero when any row fails outside the allow-list. No dependency.
import { readFileSync, readdirSync, writeFileSync, existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { compareAll, scanRawCodes, summarize } from "./compare-lib.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const opt = (name, dflt) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? args[i + 1] : dflt;
};
const out = resolve(opt("out", join(here, "..", "..", "docs/features/RF-15-manager-workspace-prototype-fidelity/evidence")));
const baseline = args.includes("--baseline");
const map = JSON.parse(readFileSync(join(here, "fidelity-map.json"), "utf8"));
const dir = join(out, "measurements");

const sets = { prototype: {}, product: {} };
if (existsSync(dir)) {
  for (const f of readdirSync(dir).filter((n) => n.endsWith(".json"))) {
    const m = JSON.parse(readFileSync(join(dir, f), "utf8"));
    sets[m.side][`${m.frame}-${m.width}`] = m;
  }
}

const results = compareAll(map, sets.prototype, sets.product);
const sum = summarize(results);

// global checks per product frame: raw codes, orange text, horizontal scroll, third-party requests
const globals = [];
for (const [key, m] of Object.entries(sets.product)) {
  const raw = scanRawCodes(m.text ?? "", map.rawCodeAllow);
  globals.push({ key, check: "raw codes", ok: raw.length === 0, detail: raw.join(", ") });
  globals.push({ key, check: "no orange text", ok: (m.orangeText ?? []).length === 0, detail: (m.orangeText ?? []).join(" | ") });
  globals.push({ key, check: "no horizontal scroll", ok: m.docW <= m.winW, detail: `docW ${m.docW} winW ${m.winW}` });
  globals.push({ key, check: "no third-party request", ok: (m.external ?? []).length === 0, detail: (m.external ?? []).join(", ") });
}
const globalFails = globals.filter((g) => !g.ok);
const mapGroups = {};
for (const r of map.rows) mapGroups[r.group] = (mapGroups[r.group] ?? 0) + 1;
const unusedAllow = map.allow.filter((a) => !a.informational && !(a.id in sum.allowUsed));

const name = baseline ? "baseline-report" : "report";
const fmt = (v) => (Array.isArray(v) ? `[${v.join(", ")}]` : String(v));
const lines = [];
lines.push(`# Fidelity report${baseline ? " (baseline, before any fix)" : ""}`, "");
lines.push(`Frames measured: prototype ${Object.keys(sets.prototype).length}, product ${Object.keys(sets.product).length}. Map rows: ${map.rows.length}.`);
lines.push(`Property checks: ${sum.total.pass} pass, ${sum.total.allowed} allowed, ${sum.total.fail} fail. Global checks failing: ${globalFails.length}.`, "");
lines.push("## Rows per component", "", "| Group | Map rows | Checks failing | Checks allowed |", "|---|---|---|---|");
for (const g of Object.keys(mapGroups)) lines.push(`| ${g} | ${mapGroups[g]} | ${sum.groups[g]?.fail ?? 0} | ${sum.groups[g]?.allowed ?? 0} |`);
lines.push("", "## Allow-list entries used", "");
for (const a of map.allow) {
  const used = sum.allowUsed[a.id];
  lines.push(`- ${a.id}${a.informational ? " (informational, nothing to compare)" : ""}: ${a.reason}${used ? ` Used ${used.length} time(s): ${used.slice(0, 6).join("; ")}${used.length > 6 ? "; ..." : ""}.` : a.informational ? "" : " Not used in this run."}`);
}
lines.push("", "## Failures", "");
if (sum.failures.length === 0) lines.push("None.");
else {
  lines.push("| Row | Frame | Width | Property | Prototype | Product | Rule | Detail |", "|---|---|---|---|---|---|---|---|");
  for (const f of sum.failures) lines.push(`| ${f.id} | ${f.frame} | ${f.width} | ${f.prop} | ${fmt(f.p ?? "-")} | ${fmt(f.w ?? "-")} | ${f.kind} | ${f.detail} |`);
}
lines.push("", "## Global checks (product frames)", "");
if (globalFails.length === 0) lines.push("All pass: no raw code, no orange text, no horizontal scroll, no third-party request.");
else for (const g of globalFails) lines.push(`- ${g.key}: ${g.check} FAILED: ${g.detail}`);
if (unusedAllow.length) lines.push("", `Allow-list entries never used: ${unusedAllow.map((a) => a.id).join(", ")}.`);
const failing = sum.total.fail + globalFails.length;
lines.push("", `Result: ${failing === 0 ? "PASS" : "FAIL"} (${failing} unexplained difference(s)).`, "");
writeFileSync(join(out, `${name}.md`), lines.join("\n"));
writeFileSync(join(out, `${name}.json`), JSON.stringify({ baseline, total: sum.total, groups: sum.groups, mapGroups, allowUsed: sum.allowUsed, failures: sum.failures, globals: globalFails }, null, 1));
console.log(`${name}: ${sum.total.pass} pass, ${sum.total.allowed} allowed, ${sum.total.fail} fail, ${globalFails.length} global fail`);
process.exitCode = failing === 0 ? 0 : 1;
