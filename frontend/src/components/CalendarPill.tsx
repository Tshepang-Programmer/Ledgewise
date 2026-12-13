// frontend/src/components/CalendarPill.tsx
import type { CalendarItem } from "../api";
import { formatRandCompact, STATUS_LABELS, STATUS_MARKS } from "../calendarDates";
import { formatDate } from "../planDates";
import "./Calendar.css";

type CalendarPillProps = {
  item: CalendarItem;
  showAmount?: boolean;
  onSelect: (item: CalendarItem) => void;
};

// One due date as a small coloured pill. Clicking it opens that day.
export default function CalendarPill({ item, showAmount = false, onSelect }: CalendarPillProps) {
  const amount = formatRandCompact(item.amount_cents);
  return (
    <button
      className="cal-pill"
      type="button"
      data-status={item.status}
      title={`${item.plan_name} · ${amount} · ${STATUS_LABELS[item.status]}`}
      aria-label={`${item.plan_name}, ${amount}, ${STATUS_LABELS[item.status].toLowerCase()}, due ${formatDate(item.due_date)}`}
      onClick={() => onSelect(item)}
    >
      <span className="cal-pill-mark" aria-hidden="true">
        {STATUS_MARKS[item.status]}
      </span>
      <span className="cal-pill-name">{item.plan_name}</span>
      {showAmount && <span className="cal-pill-amount">{amount}</span>}
    </button>
  );
}