import { describe, expect, it } from "vitest";

const sources = import.meta.glob(["/src/**/*.ts", "/src/**/*.tsx", "!/src/**/*.test.*"], {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

describe("untrusted text", () => {
  it("no component uses dangerouslySetInnerHTML", () => {
    expect(Object.keys(sources).length).toBeGreaterThan(5);
    for (const [path, text] of Object.entries(sources)) {
      expect(text.includes("dangerouslySetInnerHTML"), path).toBe(false);
      expect(/\.innerHTML\s*=/.test(text), path).toBe(false);
      expect(/\beval\(/.test(text), path).toBe(false);
    }
  });
});
