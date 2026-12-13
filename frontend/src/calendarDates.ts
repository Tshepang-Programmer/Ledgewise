// frontend/src/calendarDates.ts
import type { CalendarItem, CalendarStatus } from "./api";

export type CalendarView = "day" | "week" | "month" | "year";
export const CALENDAR_VIEWS: CalendarView[] = ["day", "week", "month", "year"];

// All dates are "YYYY-MM-DD" text. The maths goes through UTC so daylight saving
// can never move a date, and weeks start on Monday (as they do in South Africa).

function parts(iso: string): [number, number, number] {
  const [year, month, day] = iso.split("-").map(Number);
  return [year, month, day];
}

function toUtc(iso: string): Date {
  const [year, month, day] = parts(iso);
  return new Date(Date.UTC(year, month - 1, day));
}

function fromUtc(date: Date): string {
  const month = String(date.getUTCMonth() + 1).padStart(2, "0");
  const day = String(date.getUTCDate()).padStart(2, "0");
  return `${date.getUTCFullYear()}-${month}-${day}`;
}

export function addDays(iso: string, days: number): string {
  const date = toUtc(iso);
  date.setUTCDate(date.getUTCDate() + days);
  return fromUtc(date);
}

// Moves by whole months, keeping the day where it exists (31 Jan + 1 month = 28 Feb).
export function addMonths(iso: string, months: number): string {
  const [year, month, day] = parts(iso);
  const target = new Date(Date.UTC(year, month - 1 + months, 1));
  const lastDay = new Date(
    Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0),
  ).getUTCDate();
  target.setUTCDate(Math.min(day, lastDay));
  return fromUtc(target);
}

export function startOfWeek(iso: string): string {
  const mondayBased = (toUtc(iso).getUTCDay() + 6) % 7;
  return addDays(iso, -mondayBased);
}

export function startOfMonth(iso: string): string {
  const [year, month] = parts(iso);
  return fromUtc(new Date(Date.UTC(year, month - 1, 1)));
}

export function monthOf(iso: string): number {
  return parts(iso)[1] - 1; // 0 to 11
}

export function dayOfMonth(iso: string): number {
  return parts(iso)[2];
}

export function weekDays(anchor: string): string[] {
  const first = startOfWeek(anchor);
  return Array.from({ length: 7 }, (_, index) => addDays(first, index));
}

// The weeks shown for a month: from the Monday on or before the 1st, for as
// many whole weeks as it takes to reach the end of the month.
export function monthWeeks(anchor: string): string[][] {
  const first = startOfMonth(anchor);
  const last = addDays(addMonths(first, 1), -1);
  const weeks: string[][] = [];
  let monday = startOfWeek(first);
  while (monday <= last) {
    weeks.push(weekDays(monday));
    monday = addDays(monday, 7);
  }
  return weeks;
}

export function yearMonths(anchor: string): string[] {
  const year = parts(anchor)[0];
  return Array.from({ length: 12 }, (_, index) => `${year}-${String(index + 1).padStart(2, "0")}-01`);
}

// The dates the API must be asked for to draw a view.
export function rangeFor(view: CalendarView, anchor: string): { from: string; to: string } {
  switch (view) {
    case "day":
      return { from: anchor, to: anchor };
    case "week": {
      const days = weekDays(anchor);
      return { from: days[0], to: days[6] };
    }
    case "month": {
      const weeks = monthWeeks(anchor);
      return { from: weeks[0][0], to: weeks[weeks.length - 1][6] };
    }
    case "year": {
      const year = parts(anchor)[0];
      return { from: `${year}-01-01`, to: `${year}-12-31` };
    }
  }
}

export function shiftAnchor(view: CalendarView, anchor: string, direction: 1 | -1): string {
  switch (view) {
    case "day":
      return addDays(anchor, direction);
    case "week":
      return addDays(anchor, 7 * direction);
    case "month":
      return addMonths(anchor, direction);
    case "year":
      return addMonths(anchor, 12 * direction);
  }
}

function format(iso: string, options: Intl.DateTimeFormatOptions): string {
  return toUtc(iso).toLocaleDateString("en-ZA", { ...options, timeZone: "UTC" });
}

export function titleFor(view: CalendarView, anchor: string): string {
  switch (view) {
    case "day":
      return format(anchor, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    case "week": {
      const days = weekDays(anchor);
      const from = format(days[0], { day: "numeric", month: "short" });
      const to = format(days[6], { day: "numeric", month: "short", year: "numeric" });
      return `${from} – ${to}`;
    }
    case "month":
      return format(anchor, { month: "long", year: "numeric" });
    case "year":
      return String(parts(anchor)[0]);
  }
}

export function monthName(iso: string): string {
  return format(iso, { month: "long" });
}

export function weekdayShort(iso: string): string {
  return format(iso, { weekday: "short" });
}

export const WEEKDAY_HEADINGS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function groupByDate(items: CalendarItem[]): Map<string, CalendarItem[]> {
  const grouped = new Map<string, CalendarItem[]>();
  for (const item of items) {
    const list = grouped.get(item.due_date);
    if (list) list.push(item);
    else grouped.set(item.due_date, [item]);
  }
  return grouped;
}

// What one dot or pill says at a glance, most urgent first.
const URGENCY: CalendarStatus[] = ["overdue", "upcoming", "paid", "skipped"];

export function mostUrgent(items: CalendarItem[]): CalendarStatus {
  return URGENCY.find((status) => items.some((item) => item.status === status)) ?? "skipped";
}

const compactRand = new Intl.NumberFormat("en-ZA", {
  style: "currency",
  currency: "ZAR",
  maximumFractionDigits: 0,
});

// "R8 500" for a pill, where there is no room for cents.
export function formatRandCompact(cents: number): string {
  return compactRand.format(Math.round(cents / 100));
}

export const STATUS_LABELS: Record<CalendarStatus, string> = {
  paid: "Paid",
  skipped: "Skipped",
  overdue: "Overdue",
  upcoming: "Upcoming",
};

// A symbol as well as a colour, so status doesn't depend on seeing red or green.
export const STATUS_MARKS: Record<CalendarStatus, string> = {
  paid: "✓",
  skipped: "–",
  overdue: "!",
  upcoming: "•",
};