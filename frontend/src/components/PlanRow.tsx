// frontend/src/components/PlanRow.tsx
import { useState } from "react";

import type { Category, PaymentPlan } from "../api";
import { errorMessage } from "../errors";
import { describeSchedule, describeStats } from "../planDates";
import "./Planner.css";
import "./Transactions.css";

type PlanRowProps = {
  plan: PaymentPlan;
  category: Category | undefined;
  onEdit: (plan: PaymentPlan) => void;
  onPrice: (plan: PaymentPlan) => void;
  onDelete: (plan: PaymentPlan) => Promise<void>;
};

export default function PlanRow({ plan, category, onEdit, onPrice, onDelete }: PlanRowProps) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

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
    <div className="pp-row pp-plan">
      <div className="pp-main">
        <span className="pp-name">{plan.name}</span>
        <span className="pp-meta">
          {plan.plan_type === "investment" ? "Investment · " : ""}
          {describeSchedule(plan)}
          {category ? ` · ${category.name}` : ""}
        </span>
        <span className="pp-meta">{describeStats(plan)}</span>
      </div>

      {confirming ? (
        <div className="tx-confirm">
          <p className="tx-confirm-text">
            Delete this {plan.plan_type === "investment" ? "investment" : "bill"}? Payments already
            made stay in Transactions.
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
        <div className="tx-actions">
          {plan.plan_type === "bill" && (
            <button className="tx-action" type="button" onClick={() => onPrice(plan)}>
              Price change?
            </button>
          )}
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
      )}

      {error && (
        <p className="tx-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}