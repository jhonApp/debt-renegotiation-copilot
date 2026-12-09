import { describe, expect, it } from "vitest";
import { formatCents } from "./money";

const nb = (s: string) => s.replace(/\s/g, " ");

describe("money", () => {
  it("formats cents as pt-BR BRL", () => {
    expect(nb(formatCents(0))).toBe("R$ 0,00");
    expect(nb(formatCents(5))).toBe("R$ 0,05");
    expect(nb(formatCents(66250))).toBe("R$ 662,50");
    expect(nb(formatCents(1590000))).toBe("R$ 15.900,00");
    expect(nb(formatCents(123456789))).toBe("R$ 1.234.567,89");
  });

  it("never loses precision up to max cents", () => {
    // 2^53-1 cents: the last digits must survive (a float division would round them).
    expect(nb(formatCents(Number.MAX_SAFE_INTEGER))).toBe("R$ 90.071.992.547.409,91");
  });

  it("rejects values that are not safe integers", () => {
    expect(formatCents(1.5)).toBe("valor inválido");
    expect(formatCents(Number.NaN)).toBe("valor inválido");
  });
});

describe("formatCentsParts", () => {
  it("formatCentsParts matches formatCents", async () => {
    const { formatCentsParts } = await import("./money");
    for (const cents of [0, 5, 66250, 1590000, 123456789]) {
      const { symbol, number } = formatCentsParts(cents);
      expect(symbol).toBe("R$");
      expect(`${symbol} ${number}`).toBe(nb(formatCents(cents)));
    }
  });
});
