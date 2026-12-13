// frontend/src/components/CalendarYear.tsx
import type { CalendarItem } from "../api";
import {
  dayOfMonth,
  formatRandCompact,
  monthName,
  monthOf,
  monthWeeks,
  mostUrgent,
  WEEKDAY_HEADINGS,
} from "../calendarDates";
import "./Calendar.css";

type CalendarYearProps = {
  months: string[]; // the first day of each of the twelve months
  today: string;
  byDate: Map<string, CalendarItem[]>;
  onOpenDay: (date: string) => void;
  onOpenMonth: (date: string) => void;
};

// Twelve small months. A day with bills gets a dot coloured by its most urgent
// bill; each month heading shows how much is still to pay in it.
export default function CalendarYear({
  months,
  today,
  byDate,
  onOpenDay,
  onOpenMonth,
}: CalendarYearProps) {
  return (
    <div className="cal-year">
      {months.map((first) => {
        const month = monthOf(first);
        let toPay = 0;
        for (const [date, items] of byDate) {
          if (monthOf(date) !== month) continue;
          for (const item of items) {
            if (item.status === "overdue" || item.status === "upcoming") toPay += item.amount_cents;
          }
        }
        return (
          <section key={first} className="cal-mini" aria-label={monthName(first)}>
            <button className="cal-mini-heading" type="button" onClick={() => onOpenMonth(first)}>
              <span>{monthName(first)}</span>
              {toPay > 0 && <span className="cal-mini-total">{formatRandCompact(toPay)} to pay</span>}
            </button>
            <div className="cal-mini-grid">
              {WEEKDAY_HEADINGS.map((name) => (
                <span key={name} className="cal-mini-weekday" aria-hidden="true">
                  {name[0]}
                </span>
              ))}
              {monthWeeks(first)
                .flat()
                .map((date) => {
                  if (monthOf(date) !== month) return <span key={date} />;
                  const items = byDate.get(date) ?? [];
                  const has = items.length > 0;
                  return (
                    <button
                      key={date}
                      className="cal-mini-day"
                      type="button"
                      data-today={date === today}
                      data-status={has ? mostUrgent(items) : undefined}
                      disabled={!has}
                      aria-label={`${date}, ${items.length} ${items.length === 1 ? "bill" : "bills"}`}
                      onClick={() => onOpenDay(date)}
                    >
                      {dayOfMonth(date)}
                    </button>
                  );
                })}
            </div>
          </section>
        );
      })}
    </div>
  );
}