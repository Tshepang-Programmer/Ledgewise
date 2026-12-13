// frontend/src/components/PayDialog.tsx
import { useEffect, useId, useRef, useState, type FormEvent, type MouseEvent } from "react";

import type { UpcomingItem } from "../api";
import { errorMessage } from "../errors";
import { centsToInput, formatRand, parseRand } from "../money";
import { formatDate } from "../planDates";
import { toDateInput } from "../transactionGroups";
import "./Transactions.css";

// Anything that can be paid: an upcoming item, or a calendar item that isn't resolved yet.
export type PayTarget = Pick<UpcomingItem, "plan_id" | "plan_name" | "due_date" | "amount_cents">;

type PayDialogProps = {
  item: PayTarget;
  onClose: () => void;
  onPay: (input: { amount_cents: number; paid_on: string }) => Promise<void>;
};

// Marking a bill paid. The amount and date start as the plan's amount and
// today, but the real bill is often a little different, so both can change.
export default function PayDialog({ item, onClose, onPay }: PayDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const baseId = useId();

  const [amount, setAmount] = useState(centsToInput(item.amount_cents));
  const [paidOn, setPaidOn] = useState(() => toDateInput(new Date()));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  function close() {
    dialogRef.current?.close();
  }

  function handleBackdropClick(event: MouseEvent<HTMLDialogElement>) {
    if (event.target === event.currentTarget) close();
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const cents = parseRand(amount);
    if (cents === null) {
      setError("Enter an amount greater than zero, like 8500.00.");
      return;
    }
    if (!paidOn) {
      setError("Choose the date you paid.");
      return;
    }

    setBusy(true);
    setError("");
    try {
      await onPay({ amount_cents: cents, paid_on: paidOn });
      close();
    } catch (requestError) {
      setError(errorMessage(requestError, "Could not record the payment. Please try again."));
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="tx-dialog"
      aria-labelledby={`${baseId}-title`}
      onClose={onClose}
      onClick={handleBackdropClick}
    >
      <form className="tx-dialog-body" onSubmit={handleSubmit}>
        <div>
          <h2 className="tx-dialog-title" id={`${baseId}-title`}>
            Pay {item.plan_name}
          </h2>
          <p className="pp-hint">
            Due {formatDate(item.due_date)}. Planned amount {formatRand(item.amount_cents)}.
          </p>
        </div>

        <div className="tx-field-row">
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-amount`}>
              Amount paid (R)
            </label>
            <input
              id={`${baseId}-amount`}
              className="tx-input"
              inputMode="decimal"
              autoComplete="off"
              value={amount}
              disabled={busy}
              onChange={(event) => setAmount(event.target.value)}
            />
          </div>
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-paid-on`}>
              Paid on
            </label>
            <input
              id={`${baseId}-paid-on`}
              className="tx-input"
              type="date"
              value={paidOn}
              disabled={busy}
              onChange={(event) => setPaidOn(event.target.value)}
            />
          </div>
        </div>

        <p className="pp-hint">This adds a money-out transaction to your Transactions page.</p>

        {error && (
          <p className="tx-error" role="alert">
            {error}
          </p>
        )}

        <div className="tx-dialog-footer">
          <button className="tx-button tx-button-quiet" type="button" onClick={close}>
            Cancel
          </button>
          <button className="tx-button" type="submit" disabled={busy}>
            {busy ? "Saving…" : "Mark as paid"}
          </button>
        </div>
      </form>
    </dialog>
  );
}