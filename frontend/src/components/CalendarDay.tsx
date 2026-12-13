// frontend/src/components/CalendarDay.tsx
import type { CalendarItem } from "../api";
import { STATUS_LABELS } from "../calendarDates";
import { formatRand } from "../money";
import { formatDate } from "../planDates";
import "./Calendar.css";
import "./Planner.css";
import "./Transactions.css";

type CalendarDayProps = {
  items: CalendarItem[];
  busyKey: string;
  onPay: (item: CalendarItem) => void;
  onSkip: (item: CalendarItem) => void;
};

// One day as a list. This is where a bill can be paid or skipped from the calendar.
export default function CalendarDay({ items, busyKey, onPay, onSkip }: CalendarDayProps) {
  if (items.length === 0) {
    return (
      <div className="planner-empty">
        <p className="planner-empty-title">Nothing due this day</p>
      </div>
    );
  }

  return (
    <div className="pp-list">
      {items.map((item) => {
        const key = `${item.plan_id}:${item.due_date}`;
        const open = item.status === "overdue" || item.status === "upcoming";
        return (
          <div key={key} className="pp-row" data-status={item.status}>
            <div className="pp-main">
              <span className="pp-name">{item.plan_name}</span>
              <span className="cal-status" data-status={item.status}>
                {STATUS_LABELS[item.status]}
                {item.status === "paid" && item.paid_on ? ` on ${formatDate(item.paid_on)}` : ""}
              </span>
            </div>
            <span className="pp-amount">{formatRand(item.amount_cents)}</span>
            {open && (
              <div className="pp-buttons">
                <button
                  className="tx-button"
                  type="button"
                  disabled={busyKey === key}
                  onClick={() => onPay(item)}
                >
                  Pay
                </button>
                <button
                  className="tx-button tx-button-quiet"
                  type="button"
                  disabled={busyKey === key}
                  onClick={() => onSkip(item)}
                >
                  Skip
                </button>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}