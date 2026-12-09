// @vitest-environment node
import { describe, expect, it } from "vitest";
import { list, read } from "./readfile";

const tokens = read("src/styles/tokens.css");
const allCss = list("src/styles")
  .map((f) => read(`src/styles/${f}`))
  .join("\n");

function token(name: string): string {
  const m = new RegExp(`${name}: *(#[0-9a-fA-F]{6})`).exec(tokens);
  if (!m) throw new Error(`token ${name} not declared`);
  return m[1].toLowerCase();
}

function luminance(hex: string): number {
  const channel = (i: number) => {
    const v = parseInt(hex.slice(1 + i * 2, 3 + i * 2), 16) / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(0) + 0.7152 * channel(1) + 0.0722 * channel(2);
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

describe("design tokens", () => {
  it("declares the design tokens", () => {
    expect(token("--c-orange")).toBe("#ff6a13");
    expect(token("--c-offwhite")).toBe("#eee9e1");
    expect(token("--c-graphite")).toBe("#2b2a28");
    expect(token("--c-warm-grey")).toBe("#8c8279");
    expect(token("--c-light-grey")).toBe("#d9d6d2");
    expect(token("--c-blue")).toBe("#2b3fff");
    expect(token("--c-taupe")).toBe("#8a7b70");
    expect(tokens).toContain("--r-panel: 32px");
    expect(tokens).toContain("--r-pill: 999px");
    expect(tokens).toContain("--focus-ring: 3px");
    expect(tokens).toMatch(/Hanken Grotesk/);
  });

  it("orange is never a text colour", () => {
    // every `color` declaration (property exactly `color`) may not use the orange token or its raw value.
    const declarations = allCss.split(/[;{}]/).map((d) => d.trim());
    const offenders = declarations.filter((d) => /^color\s*:/.test(d) && /--c-orange|#ff6a13/i.test(d));
    expect(offenders).toEqual([]);
    // blue only as the focus colour and in the sparkle (never as a text colour either)
    const blue = allCss.split("\n").filter((l) => /--c-blue|#2b3fff/i.test(l) && !l.includes("--c-blue:"));
    for (const line of blue) expect(line).toMatch(/--focus:|sparkle/);
  });

  it("every text pair is at least 4.5:1", () => {
    const orange = token("--c-orange");
    const offwhite = token("--c-offwhite");
    const white = "#ffffff";
    const graphite = token("--c-graphite");
    const muted = token("--c-muted");
    const lightGrey = token("--c-light-grey");
    const pairs: [string, string, string][] = [
      ["graphite on orange", graphite, orange],
      ["graphite on off-white", graphite, offwhite],
      ["graphite on white", graphite, white],
      ["graphite on light grey", graphite, lightGrey],
      ["muted on off-white", muted, offwhite],
      ["muted on white", muted, white],
      ["muted on light grey", muted, lightGrey],
      ["white on graphite", white, graphite],
      ["light grey on graphite", lightGrey, graphite],
      ["graphite on white chip", graphite, white],
      ["white on graphite chip", white, graphite],
      ["muted on white rule result", muted, white],
    ];
    for (const [name, fg, bg] of pairs) {
      expect(contrast(fg, bg), name).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("the focus ring blue is visible against the surfaces (3:1 non-text)", () => {
    for (const bg of ["#ffffff", token("--c-offwhite")]) {
      expect(contrast(token("--c-blue"), bg)).toBeGreaterThanOrEqual(3);
    }
  });
});
