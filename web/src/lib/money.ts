// Integer cents to a pt-BR BRL string (ADR-007). No float arithmetic on the value: the whole part
// goes through Intl as a BigInt (exact up to 2^53-1) and the two fraction digits are appended.
const brl = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
  minimumFractionDigits: 0,
  maximumFractionDigits: 0,
});

export function formatCents(cents: number): string {
  if (!Number.isSafeInteger(cents)) return "valor inválido";
  const abs = Math.abs(cents);
  const whole = Math.floor(abs / 100);
  const fraction = String(abs - whole * 100).padStart(2, "0");
  const text = brl.format(BigInt(whole));
  return `${cents < 0 ? "-" : ""}${text},${fraction}`;
}

/** Presentation only: the currency symbol and the number of `formatCents`, split (same digits). */
export function formatCentsParts(cents: number): { symbol: string; number: string } {
  const text = formatCents(cents);
  const match = /^(-?R\$)\s+(.*)$/.exec(text);
  return match ? { symbol: match[1], number: match[2] } : { symbol: "", number: text };
}
