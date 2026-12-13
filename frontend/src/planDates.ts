// frontend/src/planDates.ts
import type { Frequency, PaymentPlan } from "./api";
import { formatRand } from "./money";

export const FREQUENCY_LABELS: Record<Frequency, string> = {
  weekly: "Weekly",
  fortnightly: "Fortnightly",
  monthly: "Monthly",
  quarterly: "Quarterly",
  yearly: "Yearly",
};

export const FREQUENCIES = Object.keys(FREQUENCY_LABELS) as Frequency[];

// "1 Dec 2026". The date is built from its parts, so no timezone can shift it.
export function formatDate(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-ZA", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

// Whole days from one "YYYY-MM-DD" to another. UTC avoids daylight-saving
// hours skewing the count.
export function daysBetween(from: string, to: string): number {
  const [fy, fm, fd] = from.split("-").map(Number);
  const [ty, tm, td] = to.split("-").map(Number);
  return Math.round((Date.UTC(ty, tm - 1, td) - Date.UTC(fy, fm - 1, fd)) / 86_400_000);
}

function plural(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

// How far away a due date is, in words.
export function dueLabel(due: string, today: string): string {
  const days = daysBetween(today, due);
  if (days < 0) return `Overdue by ${plural(-days, "day", "days")}`;
  if (days === 0) return "Due today";
  if (days === 1) return "Due tomorrow";
  return `Due in ${days} days`;
}

// "R8 500,00 · Monthly from 1 Nov 2026 until 1 Oct 2027"
export function describeSchedule(plan: PaymentPlan): string {
  const parts = [
    formatRand(plan.amount_cents),
    `${FREQUENCY_LABELS[plan.frequency]} from ${formatDate(plan.start_date)}`,
  ];
  if (plan.end_date) parts.push(`until ${formatDate(plan.end_date)}`);
  return parts.join(" · ");
}

// "2 payments · R17 000,00 paid · Next due 1 Jan 2027"
export function describeStats(plan: PaymentPlan): string {
  const { stats } = plan;
  const parts = [
    plural(stats.payments_completed, "payment", "payments"),
    `${formatRand(stats.total_paid_cents)} paid`,
  ];
  if (stats.next_due_date) parts.push(`Next due ${formatDate(stats.next_due_date)}`);
  else parts.push("Nothing left to pay");
  if (stats.remaining_payments !== null && stats.remaining_payments > 0) {
    parts.push(`${stats.remaining_payments} left`);
  }
  return parts.join(" · ");
}