// @vitest-environment node
import react from "@vitejs/plugin-react";
import { build } from "vite";
import { describe, expect, it } from "vitest";

declare const process: { cwd(): string };

const SECRET_PATTERNS = [/sk-[A-Za-z0-9_-]{10,}/, /OPENROUTER/i, /api[_-]?key/i, /Bearer\s/];

describe("bundle", () => {
  it("bundle contains no key or secret pattern", async () => {
    const result = await build({
      root: process.cwd(),
      configFile: false,
      logLevel: "silent",
      plugins: [react()],
      build: { write: false, minify: false },
    });
    const outputs = (Array.isArray(result) ? result : [result]).flatMap((r) =>
      "output" in r ? r.output : [],
    );
    expect(outputs.length).toBeGreaterThan(0);
    for (const out of outputs) {
      const text = out.type === "chunk" ? out.code : String(out.source);
      for (const pattern of SECRET_PATTERNS) {
        expect(pattern.test(text), `${out.fileName} matches ${pattern}`).toBe(false);
      }
    }
  }, 60_000);
});
