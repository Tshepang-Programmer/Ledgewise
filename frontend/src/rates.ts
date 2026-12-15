// frontend/src/rates.ts

// Interest rates travel as whole basis points (1175 is 11.75%), so no decimal
// fraction ever touches the maths. These helpers convert to and from the text
// a person types. Everything here is integer arithmetic on purpose.

// "11.75", "11,75" or "11.75%" becomes 1175. Anything that isn't a rate from 0
// to 100 with at most two decimals becomes null.
export function parseRate(input: string): number | null {
  const text = input.trim().replace("%", "").replace(",", ".").trim();
  if (!/^\d{1,3}(\.\d{1,2})?$/.test(text)) return null;
  const [whole, fraction = ""] = text.split(".");
  const basisPoints = Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
  return basisPoints <= 10_000 ? basisPoints : null;
}

// 1175 becomes "11.75%", 1200 becomes "12%", 1150 becomes "11.5%".
export function formatRate(basisPoints: number): string {
  const whole = Math.floor(basisPoints / 100);
  const fraction = basisPoints % 100;
  if (fraction === 0) return `${whole}%`;
  const digits = String(fraction).padStart(2, "0").replace(/0$/, "");
  return `${whole}.${digits}%`;
}

// 1175 becomes "11.75" for an input box.
export function rateToInput(basisPoints: number): string {
  return formatRate(basisPoints).replace("%", "");
}

// 240 becomes "20 years", 18 becomes "1 year 6 months", 6 becomes "6 months".
export function formatTerm(months: number): string {
  const years = Math.floor(months / 12);
  const rest = months % 12;
  const parts: string[] = [];
  if (years > 0) parts.push(`${years} ${years === 1 ? "year" : "years"}`);
  if (rest > 0) parts.push(`${rest} ${rest === 1 ? "month" : "months"}`);
  return parts.join(" ");
}