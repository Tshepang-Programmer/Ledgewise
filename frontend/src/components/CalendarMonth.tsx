// frontend/src/components/CalendarMonth.tsx
import type { CalendarItem } from "../api";
import { dayOfMonth, monthOf, monthWeeks, WEEKDAY_HEADINGS } from "../calendarDates";
import CalendarPill from "./CalendarPill";
import "./Calendar.css";

const PILLS_PER_DAY = 3;

type CalendarMonthProps = {
  anchor: string;
  today: string;
  byDate: Map<string, CalendarItem[]>;
  onOpenDay: (date: string) => void;
};

export default function CalendarMonth({ anchor, today, byDate, onOpenDay }: CalendarMonthProps) {
  const weeks = monthWeeks(anchor);
  const month = monthOf(anchor);

  return (
    <div className="cal-month" role="grid" aria-label="Month">
      <div className="cal-weekdays" role="row">
        {WEEKDAY_HEADINGS.map((name) => (
          <span key={name} className="cal-weekday" role="columnheader">
            {name}
          </span>
        ))}
      </div>
      {weeks.map((week) => (
        <div key={week[0]} className="cal-week" role="row">
          {week.map((date) => {
            const items = byDate.get(date) ?? [];
            const hidden = items.length - PILLS_PER_DAY;
            return (
              <div
                key={date}
                className="cal-cell"
                role="gridcell"
                data-today={date === today}
                data-outside={monthOf(date) !== month}
              >
                <button
                  className="cal-daynumber"
                  type="button"
                  aria-label={`Open ${date}`}
                  onClick={() => onOpenDay(date)}
                >
                  {dayOfMonth(date)}
                </button>
                {items.slice(0, PILLS_PER_DAY).map((item) => (
                  <CalendarPill
                    key={`${item.plan_id}:${item.due_date}`}
                    item={item}
                    onSelect={() => onOpenDay(date)}
                  />
                ))}
                {hidden > 0 && (
                  <button className="cal-more" type="button" onClick={() => onOpenDay(date)}>
                    +{hidden} more
                  </button>
                )}
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}