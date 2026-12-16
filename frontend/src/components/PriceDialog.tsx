// frontend/src/components/PriceDialog.tsx
import { useEffect, useId, useRef, useState, type MouseEvent } from "react";

import { projectPrice, type PaymentPlan, type PriceProjection } from "../api";
import { errorMessage } from "../errors";
import { formatRand, parseRand } from "../money";
import { formatDate } from "../planDates";
import "./ExtraPayment.css";
import "./Planner.css";
import "./Transactions.css";

type PriceDialogProps = {
  plan: PaymentPlan;
  onClose: () => void;
};

type Loaded = { key: string; projection: PriceProjection };
type Failure = { key: string; message: string };

const DEBOUNCE_MS = 400;

export default function PriceDialog({ plan, onClose }: PriceDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const baseId = useId();

  const [amount, setAmount] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);

  const cents = parseRand(amount);
  const key = cents === null ? "" : `${cents}|${fromDate}`;

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  useEffect(() => {
    if (cents === null) return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      projectPrice(plan.id, cents, fromDate)
        .then((projection) => {
          if (!cancelled) setLoaded({ key, projection });
        })
        .catch((requestError: unknown) => {
          if (!cancelled) {
            setFailure({ key, message: errorMessage(requestError, "Could not work that out.") });
          }
        });
    }, DEBOUNCE_MS);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [plan.id, cents, fromDate, key]);

  function close() {
    dialogRef.current?.close();
  }

  function handleBackdropClick(event: MouseEvent<HTMLDialogElement>) {
    if (event.target === event.currentTarget) close();
  }

  const projection = loaded !== null && loaded.key === key ? loaded.projection : null;
  const failed = failure !== null && failure.key === key ? failure.message : "";
  const waiting = key !== "" && projection === null && failed === "";
  const typedBadly = amount.trim() !== "" && cents === null;

  return (
    <dialog
      ref={dialogRef}
      className="tx-dialog"
      aria-labelledby={`${baseId}-title`}
      onClose={onClose}
      onClick={handleBackdropClick}
    >
      <div className="tx-dialog-body">
        <div>
          <h2 className="tx-dialog-title" id={`${baseId}-title`}>
            What if the price changes? {plan.name}
          </h2>
          <p className="pp-hint">
            It costs <strong>{formatRand(plan.amount_cents)}</strong> now. Try a new price to
            see what the next 12 months would cost. Nothing is saved.
          </p>
        </div>

        <div className="tx-field-row">
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-amount`}>
              New price
            </label>
            <input
              id={`${baseId}-amount`}
              className="tx-input"
              inputMode="decimal"
              placeholder="999"
              autoComplete="off"
              autoFocus
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
            />
          </div>
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-from`}>
              From (optional)
            </label>
            <input
              id={`${baseId}-from`}
              className="tx-input"
              type="date"
              value={fromDate}
              onChange={(event) => setFromDate(event.target.value)}
            />
          </div>
        </div>

        {typedBadly && (
          <p className="tx-error" role="alert">
            Enter a price like 999 or 999.50.
          </p>
        )}
        {failed && (
          <p className="tx-error" role="alert">
            {failed}
          </p>
        )}
        {waiting && <p className="pp-hint">Working it out…</p>}
        {key === "" && !typedBadly && <p className="pp-hint">Type a price to see the difference.</p>}

        {projection && (
          <div className="ep-preview" aria-live="polite">
            <h3 className="ep-preview-title">
              {formatDate(projection.from_date)} to {formatDate(projection.to_date)}
            </h3>
            <dl className="ep-facts">
              <dt>Payments in this time</dt>
              <dd>{projection.payments_in_window}</dd>
              <dt>At today&apos;s price</dt>
              <dd>{formatRand(projection.current_total_cents)}</dd>
              <dt>At the new price</dt>
              <dd>{formatRand(projection.new_total_cents)}</dd>
              <dt>{projection.extra_cost_cents < 0 ? "You would save" : "Extra cost"}</dt>
              <dd>
                {projection.extra_cost_cents === 0 ? (
                  "no change"
                ) : (
                  <strong className={projection.extra_cost_cents < 0 ? "ep-less" : "ep-more"}>
                    {formatRand(projection.extra_cost_cents)}
                  </strong>
                )}
              </dd>
            </dl>
            <details className="ep-assumptions">
              <summary>What this assumes</summary>
              <ul>
                {projection.assumptions.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </details>
          </div>
        )}

        <div className="tx-dialog-footer">
          <button className="tx-button tx-button-quiet" type="button" onClick={close}>
            Close
          </button>
        </div>
      </div>
    </dialog>
  );
}