// frontend/src/components/AmortisationTable.tsx
import { useEffect, useState } from "react";

import { getAmortisation, type Amortisation, type ScheduleRow } from "../api";
import { errorMessage } from "../errors";
import { formatRand } from "../money";
import { formatDate } from "../planDates";
import { formatRate } from "../rates";
import "./Planner.css";

type AmortisationTableProps = {
  planId: number;
  // Goes up whenever the loan changes, so the table reloads.
  version: number;
};

type Loaded = { key: string; data: Amortisation };
type Failure = { key: string; message: string };

const STATUS_TEXT: Record<ScheduleRow["status"], string> = {
  paid: "Paid",
  skipped: "Skipped",
  overdue: "Overdue",
  scheduled: "Planned",
};

// Every month of the loan: what goes to interest, what reduces the balance, and
// what is left. Paid, skipped and overdue months come from what really happened.
export default function AmortisationTable({ planId, version }: AmortisationTableProps) {
  const requestKey = `${planId}:${version}`;
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);

  useEffect(() => {
    let cancelled = false;
    getAmortisation(planId)
      .then((data) => {
        if (!cancelled) setLoaded({ key: requestKey, data });
      })
      .catch((requestError: unknown) => {
        if (!cancelled) {
          setFailure({
            key: requestKey,
            message: errorMessage(requestError, "Could not load the schedule."),
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [planId, requestKey]);

  if (failure?.key === requestKey) {
    return (
      <p className="tx-error" role="alert">
        {failure.message}
      </p>
    );
  }
  if (loaded === null) return <p className="pp-hint">Loading the schedule…</p>;

  const refreshing = loaded.key !== requestKey;
  const { rows } = loaded.data;

  return (
    <div className="pp-schedule" data-refreshing={refreshing}>
      <table className="pp-table">
        <caption className="pp-visually-hidden">Month-by-month repayment schedule</caption>
        <thead>
          <tr>
            <th scope="col">#</th>
            <th scope="col">Due</th>
            <th scope="col" className="pp-num">
              Rate
            </th>
            <th scope="col" className="pp-num">
              Payment
            </th>
            <th scope="col" className="pp-num">
              Interest
            </th>
            <th scope="col" className="pp-num">
              Off the loan
            </th>
            <th scope="col" className="pp-num">
              Balance
            </th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.number} data-status={row.status}>
              <td>{row.number}</td>
              <td>{formatDate(row.due_date)}</td>
              <td className="pp-num">{formatRate(row.rate_bp)}</td>
              <td className="pp-num">
                {formatRand(row.status === "scheduled" ? row.scheduled_cents : row.payment_cents)}
              </td>
              <td className="pp-num">{formatRand(row.interest_cents)}</td>
              <td className="pp-num">{formatRand(row.principal_cents)}</td>
              <td className="pp-num">{formatRand(row.closing_cents)}</td>
              <td>
                <span className="pp-status" data-status={row.status}>
                  {STATUS_TEXT[row.status]}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}