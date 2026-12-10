// frontend/src/transactionGroups.ts
import type { Transaction } from "./api";

export type DayGroup = { date: string; label: string; items: Transaction[] };

// A date as "YYYY-MM-DD" in the user's own timezone. toISOString() would give
// the UTC date, which is the wrong day for part of every evening in South Africa.
export function toDateInput(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

function dayLabel(iso: string, today: Date): string {
  const yesterday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 1);
  if (iso === toDateInput(today)) return "Today";
  if (iso === toDateInput(yesterday)) return "Yesterday";
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-ZA", {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

// The API already returns newest first, so groups are formed by walking the list.
export function groupByDay(transactions: Transaction[], today = new Date()): DayGroup[] {
  const groups: DayGroup[] = [];
  for (const transaction of transactions) {
    const last = groups[groups.length - 1];
    if (last && last.date === transaction.occurred_on) {
      last.items.push(transaction);
    } else {
      groups.push({
        date: transaction.occurred_on,
        label: dayLabel(transaction.occurred_on, today),
        items: [transaction],
      });
    }
  }
  return groups;
}