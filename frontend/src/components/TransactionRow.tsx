// frontend/src/components/TransactionRow.tsx
import { useState } from "react";

import type { Category, Transaction } from "../api";
import { errorMessage } from "../errors";
import { formatRand } from "../money";
import CategoryIcon from "./CategoryIcon";

type TransactionRowProps = {
  transaction: Transaction;
  category: Category | undefined;
  onEdit: (transaction: Transaction) => void;
  onDelete: (transaction: Transaction) => Promise<void>;
};

export default function TransactionRow({
  transaction,
  category,
  onEdit,
  onDelete,
}: TransactionRowProps) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const moneyIn = transaction.amount_cents > 0;

  async function handleDelete() {
    setBusy(true);
    setError("");
    try {
      await onDelete(transaction);
    } catch (requestError) {
      setError(errorMessage(requestError, "Could not delete. Please try again."));
      setBusy(false);
    }
  }

  return (
    <div className="tx-row">
      {category ? (
        <CategoryIcon icon={category.icon} colour={category.colour} size={36} />
      ) : (
        <CategoryIcon icon="tag" colour="none" size={36} />
      )}

      <div className="tx-main">
        <span className="tx-description">{transaction.description}</span>
        <span className="tx-category">{category ? category.name : "Uncategorised"}</span>
      </div>

      {confirming ? (
        <div className="tx-confirm">
          <p className="tx-confirm-text">Delete this transaction? This can’t be undone.</p>
          <button
            className="tx-button tx-button-danger"
            type="button"
            disabled={busy}
            onClick={() => void handleDelete()}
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
        <>
          <span className="tx-amount" data-direction={moneyIn ? "in" : "out"}>
            {moneyIn ? "+" : "−"}
            {formatRand(transaction.amount_cents)}
          </span>
          <span className="tx-actions">
            <button
              className="tx-action"
              type="button"
              aria-label={`Edit ${transaction.description}`}
              onClick={() => onEdit(transaction)}
            >
              Edit
            </button>
            <button
              className="tx-action tx-action-danger"
              type="button"
              aria-label={`Delete ${transaction.description}`}
              onClick={() => setConfirming(true)}
            >
              Delete
            </button>
          </span>
        </>
      )}

      {error && (
        <p className="tx-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}