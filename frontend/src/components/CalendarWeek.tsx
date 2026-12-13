// frontend/src/components/CalendarWeek.tsx
import type { CalendarItem } from "../api";
import { dayOfMonth, weekdayShort, weekDays } from "../calendarDates";
import CalendarPill from "./CalendarPill";
import "./Calendar.css";

type CalendarWeekProps = {
  anchor: string;
  today: string;
  byDate: Map<string, CalendarItem[]>;
  onOpenDay: (date: string) => void;
};

export default function CalendarWeek({ anchor, today, byDate, onOpenDay }: CalendarWeekProps) {
  return (
    <div className="cal-weekview">
      {weekDays(anchor).map((date) => {
        const items = byDate.get(date) ?? [];
        return (
          <div key={date} className="cal-column" data-today={date === today}>
            <button className="cal-column-heading" type="button" onClick={() => onOpenDay(date)}>
              <span className="cal-column-weekday">{weekdayShort(date)}</span>
              <span className="cal-column-number">{dayOfMonth(date)}</span>
            </button>
            {items.length === 0 && <span className="cal-column-empty">Nothing due</span>}
            {items.map((item) => (
              <CalendarPill
                key={`${item.plan_id}:${item.due_date}`}
                item={item}
                showAmount
                onSelect={() => onOpenDay(date)}
              />
            ))}
          </div>
        );
      })}
    </div>
  );
}