// frontend/src/components/DebtRow.tsx
import { useState } from "react";

import type { Category, PaymentPlan } from "../api";
import { errorMessage } from "../errors";
import { formatRand } from "../money";
import { describeStats, formatDate } from "../planDates";
import { formatRate } from "../rates";
import AmortisationTable from "./AmortisationTable";
import "./Planner.css";
import "./Transactions.css";

type DebtRowProps = {
  plan: PaymentPlan;
  category: Category | undefined;
  // Goes up whenever anything changes, so the open schedule reloads.
  version: number;
  onEdit: (plan: PaymentPlan) => void;
  onRate: (plan: PaymentPlan) => void;
  onExtra: (plan: PaymentPlan) => void;
  onDelete: (plan: PaymentPlan) => Promise<void>;
};

export default function DebtRow({
  plan,
  category,
  version,
  onEdit,
  onRate,
  onExtra,
  onDelete,
}: DebtRowProps) {
  const [showSchedule, setShowSchedule] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const debt = plan.debt;
  if (!debt) return null; // a debt row is only drawn for plans that have loan details

  const repaid = Math.max(0, Math.min(1, debt.principal_repaid_cents / debt.principal_cents));
  const percent = Math.round(repaid * 100);
  const finished = debt.balance_cents === 0;

  async function confirmDelete() {
    setBusy(true);
    setError("");
    try {
      await onDelete(plan);
    } catch (requestError) {
      setError(errorMessage(requestError, "Could not delete. Please try again."));
      setBusy(false);
    }
  }

  return (
    <div className="pp-row pp-plan pp-debt">
      <div className="pp-debt-head">
        <div className="pp-main">
          <span className="pp-name">{plan.name}</span>
          <span className="pp-meta">
            {formatRate(debt.rate_bp)} interest
            {category ? ` · ${category.name}` : ""}
            {debt.rate_bp !== debt.starting_rate_bp
              ? ` · started at ${formatRate(debt.starting_rate_bp)}`
              : ""}
          </span>
        </div>
        <div className="pp-debt-balance">
          <span className="pp-amount">{formatRand(debt.balance_cents)}</span>
          <span className="pp-meta">{finished ? "Fully repaid" : "still owed"}</span>
        </div>
      </div>

      <div
        className="pp-progress"
        role="progressbar"
        aria-label={`${plan.name} repaid`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
      >
        <div className="pp-progress-bar" style={{ width: `${percent}%` }} />
      </div>

      <div className="pp-debt-facts">
        {finished ? (
          <span className="pp-meta">Paid off.</span>
        ) : (
          <>
            <span className="pp-meta">
              Next instalment <strong>{formatRand(debt.instalment_cents)}</strong>
            </span>
            {debt.payoff_date && (
              <span className="pp-meta">
                Paid off <strong>{formatDate(debt.payoff_date)}</strong>
              </span>
            )}
            <span className="pp-meta">{debt.payments_remaining} payments left</span>
          </>
        )}
        <span className="pp-meta">{percent}% repaid</span>
        <span className="pp-meta">{describeStats(plan)}</span>
      </div>

      {debt.never_paid_off && (
        <p className="pp-warning" role="alert">
          At this rate the instalment doesn&apos;t cover the interest, so the loan never gets
          paid off. Check the rate and the amounts you are paying.
        </p>
      )}

      {confirming ? (
        <div className="tx-confirm">
          <p className="tx-confirm-text">
            Delete this loan? Payments already made stay in Transactions.
          </p>
          <button
            className="tx-button tx-button-danger"
            type="button"
            disabled={busy}
            onClick={() => void confirmDelete()}
          >
            {busy ? "Deleting…" : "Delete"}
          </button>
          <button
            className="tx-button tx-button-quiet"
            type="button"
            disabled={busy}
            onClick={() => setConfirming(false)}
          >
            Cancel
          </button>
        </div>
      ) : (
        <div className="pp-debt-actions">
          <button className="tx-button tx-button-quiet" type="button" onClick={() => onRate(plan)}>
            Interest rate
          </button>
          {!finished && (
            <button
              className="tx-button tx-button-quiet"
              type="button"
              onClick={() => onExtra(plan)}
            >
              Pay extra?
            </button>
          )}
          <button
            className="tx-button tx-button-quiet"
            type="button"
            aria-expanded={showSchedule}
            onClick={() => setShowSchedule((open) => !open)}
          >
            {showSchedule ? "Hide schedule" : "Show schedule"}
          </button>
          <div className="tx-actions">
            <button className="tx-action" type="button" onClick={() => onEdit(plan)}>
              Edit
            </button>
            <button
              className="tx-action tx-action-danger"
              type="button"
              onClick={() => setConfirming(true)}
            >
              Delete
            </button>
          </div>
        </div>
      )}

      {error && (
        <p className="tx-error" role="alert">
          {error}
        </p>
      )}

      {showSchedule && <AmortisationTable planId={plan.id} version={version} />}
    </div>
  );
}