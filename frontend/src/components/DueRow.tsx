// frontend/src/components/DueRow.tsx
import type { UpcomingItem } from "../api";
import { formatRand } from "../money";
import { dueLabel, formatDate } from "../planDates";
import "./Planner.css";
import "./Transactions.css";

type DueRowProps = {
  item: UpcomingItem;
  today: string;
  busy: boolean;
  onPay: (item: UpcomingItem) => void;
  onSkip: (item: UpcomingItem) => void;
};

// One due date: what, when, how much, and the two things you can do about it.
export default function DueRow({ item, today, busy, onPay, onSkip }: DueRowProps) {
  return (
    <div className="pp-row" data-status={item.status}>
      <div className="pp-main">
        <span className="pp-name">{item.plan_name}</span>
        <span className="pp-due" data-status={item.status}>
          {dueLabel(item.due_date, today)} · {formatDate(item.due_date)}
        </span>
      </div>
      <span className="pp-amount">{formatRand(item.amount_cents)}</span>
      <div className="pp-buttons">
        <button className="tx-button" type="button" disabled={busy} onClick={() => onPay(item)}>
          Pay
        </button>
        <button
          className="tx-button tx-button-quiet"
          type="button"
          disabled={busy}
          onClick={() => onSkip(item)}
        >
          Skip
        </button>
      </div>
    </div>
  );
}