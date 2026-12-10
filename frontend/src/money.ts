// frontend/src/money.ts

// Money is whole cents everywhere (D8). These two functions are the only place
// that turns what a person types into cents, and cents back into text.

// "125.50", "125,5", "1 250" and "R1250" all work. Returns whole cents, or null
// when the text isn't a positive amount with at most two decimals. No floats
// are involved, so 0.1 + 0.2 style surprises can't happen.
export function parseRand(text: string): number | null {
  const cleaned = text.replace(/^R/i, "").replace(/[\s ]/g, "").replace(",", ".");
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(cleaned);
  if (!match) return null;
  const rands = Number(match[1]);
  const cents = Number((match[2] ?? "").padEnd(2, "0"));
  const total = rands * 100 + cents;
  // The API's limit is R1 000 000 000; Number.isSafeInteger guards huge input.
  if (!Number.isSafeInteger(total) || total <= 0 || total > 100_000_000_000) return null;
  return total;
}

const rand = new Intl.NumberFormat("en-ZA", { style: "currency", currency: "ZAR" });

// Display only, for an amount that is already positive or negative cents.
export function formatRand(cents: number): string {
  return rand.format(Math.abs(cents) / 100);
}

// "125.50" for the edit field: plain digits, no currency symbol or grouping.
export function centsToInput(cents: number): string {
  const abs = Math.abs(cents);
  const rands = Math.trunc(abs / 100);
  const rest = String(abs % 100).padStart(2, "0");
  return `${rands}.${rest}`;
}