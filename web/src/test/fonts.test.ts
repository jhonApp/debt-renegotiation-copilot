// @vitest-environment node
import { describe, expect, it } from "vitest";
import { exists, list, read } from "./readfile";

describe("self-hosted font", () => {
  it("font files and licence are present", () => {
    expect(exists("public/fonts/HankenGrotesk-Variable.woff2")).toBe(true);
    expect(exists("public/fonts/HankenGroteskItalic-Variable.woff2")).toBe(true);
    const licence = read("public/fonts/OFL.txt");
    expect(licence).toContain("SIL OPEN FONT LICENSE Version 1.1");
    expect(licence).toContain("sha256");
  });

  it("no external url in html or css", () => {
    expect(read("index.html")).not.toMatch(/https?:\/\//);
    expect(read("src/styles.css")).not.toMatch(/https?:\/\//);
    for (const f of list("src/styles")) expect(read(`src/styles/${f}`), f).not.toMatch(/https?:\/\//);
  });
});
