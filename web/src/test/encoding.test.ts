import { describe, expect, it } from "vitest";
import indexHtml from "../../index.html?raw";

const sources = import.meta.glob("/src/**/*.{ts,tsx,css}", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

// Typical UTF-8 read as Latin-1 sequences, and the replacement character.
const MOJIBAKE = /Ã[\u0080-\u00BF]|Â[\u00A0-\u00BF]|â€|\uFFFD/;

describe("encoding", () => {
  it("sources have no mojibake", () => {
    expect(MOJIBAKE.test(indexHtml)).toBe(false);
    for (const [path, text] of Object.entries(sources)) {
      expect(MOJIBAKE.test(text), path).toBe(false);
    }
  });

  it("index.html declares utf-8 and pt-BR", () => {
    expect(indexHtml).toContain('<meta charset="UTF-8"');
    expect(indexHtml).toContain('lang="pt-BR"');
  });
});
