// Orchestrates one harness run: injects the map and the fixtures into the measuring scripts, runs them with
// `playwright-cli run-code`, stores the JSON, builds the side-by-side images and calls the comparator.
// Usage: node scripts/fidelity/run.mjs <measure-prototype|measure-product|side-by-side|compare|all> [--out DIR]
//        [--frames a,b] [--session NAME] [--proto-port N] [--product-port N]
import { spawnSync } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync, existsSync, readdirSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "..", "..");
const args = process.argv.slice(2);
const task = args[0] ?? "all";
const opt = (name, dflt) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? args[i + 1] : dflt;
};
const out = resolve(root, opt("out", "docs/features/RF-15-manager-workspace-prototype-fidelity/evidence"));
const session = opt("session", "rf15-impl");
const protoBase = `http://127.0.0.1:${opt("proto-port", "8123")}`;
const productBase = `http://127.0.0.1:${opt("product-port", "5175")}`;
const map = JSON.parse(readFileSync(join(here, "fidelity-map.json"), "utf8"));
const frames = (opt("frames", "") || map.frames.join(",")).split(",").filter(Boolean);
const rel = (p) => p.slice(root.length + 1).replaceAll("\\", "/");
const tmp = mkdtempSync(join(tmpdir(), "rf15-"));

function fixtures() {
  const dir = join(root, "web/src/test/fixtures");
  const names = ["scenario1_ready", "scenario2_missing_capacity", "scenario5_unsupported", "scenario7_forbidden", "error_internal", "health_ok", "debug_run", "debug_runs", "debug_metrics"];
  return Object.fromEntries(names.map((n) => [n, JSON.parse(readFileSync(join(dir, `${n}.json`), "utf8"))]));
}

function inject(file, values) {
  let text = readFileSync(join(here, file), "utf8");
  for (const [marker, value] of Object.entries(values)) text = text.replace(`/*${marker}*/null`, () => value);
  const target = join(tmp, file);
  writeFileSync(target, text);
  return target;
}

function runCode(script) {
  const r = spawnSync("playwright-cli", [`-s=${session}`, "run-code", `--filename=${script}`], { cwd: root, encoding: "utf8", maxBuffer: 256 * 1024 * 1024, shell: true });
  const text = (r.stdout ?? "") + (r.stderr ?? "");
  const m = /### Result\r?\n([\s\S]*?)\r?\n### Ran Playwright code/.exec(text);
  if (!m) throw new Error("no result from run-code:\n" + text.slice(0, 1500));
  try {
    return JSON.parse(m[1]);
  } catch (e) {
    throw new Error("result is not JSON: " + m[1].slice(0, 300) + (text.includes("### Error") ? "\n" + text.slice(0, 800) : ""));
  }
}

function measure(side) {
  const dir = join(out, "measurements");
  const shots = join(out, "shots");
  mkdirSync(dir, { recursive: true });
  mkdirSync(shots, { recursive: true });
  const core = readFileSync(join(here, "measure-core.js"), "utf8");
  for (const frame of frames) {
    if (side === "prototype" && false) continue;
    const script = inject(side === "prototype" ? "measure-prototype.js" : "measure-product.js", {
      MAP: JSON.stringify(map),
      FRAME: JSON.stringify(frame),
      CORE: core.trim(),
      SHOT: JSON.stringify(rel(shots)),
      PROTO_BASE: JSON.stringify(protoBase),
      PRODUCT_BASE: JSON.stringify(productBase),
      FIX: JSON.stringify(side === "product" ? fixtures() : null),
    });
    process.stdout.write(`${side} ${frame} ... `);
    const res = runCode(script);
    for (const [width, rec] of Object.entries(res.widths)) {
      writeFileSync(join(dir, `${side}-${frame}-${width}.json`), JSON.stringify({ side, frame, width: Number(width), ...rec }, null, 1));
    }
    console.log("ok");
  }
}

function sideBySide() {
  const shots = join(out, "shots");
  const dest = join(out, "side-by-side");
  mkdirSync(dest, { recursive: true });
  for (const frame of frames) {
    for (const width of [1440, 1024]) {
      const a = join(shots, `prototype-${frame}-${width}.png`);
      const b = join(shots, `product-${frame}-${width}.png`);
      if (!existsSync(a) || !existsSync(b)) continue;
      const data = (f) => "data:image/png;base64," + readFileSync(f).toString("base64");
      const script = inject("side-by-side.js", { LEFT: JSON.stringify(data(a)), RIGHT: JSON.stringify(data(b)), DEST: JSON.stringify(rel(join(dest, `${frame}-${width}.png`))), TITLE: JSON.stringify(`${frame} ${width}: prototype (left) and product (right)`) });
      process.stdout.write(`side-by-side ${frame}-${width} ... `);
      runCode(script);
      console.log("ok");
    }
  }
}

if (task === "measure-prototype" || task === "all") measure("prototype");
if (task === "measure-product" || task === "all") measure("product");
if (task === "side-by-side" || task === "all") sideBySide();
if (task === "compare" || task === "all") {
  const cmp = spawnSync(process.execPath, [join(here, "compare.mjs"), "--out", out, ...(args.includes("--baseline") ? ["--baseline"] : [])], { stdio: "inherit" });
  process.exitCode = cmp.status ?? 1;
}
