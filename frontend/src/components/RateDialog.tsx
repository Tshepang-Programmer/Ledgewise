// frontend/src/components/RateDialog.tsx
import { useEffect, useId, useRef, useState, type FormEvent, type MouseEvent } from "react";

import {
  addRateChange,
  deleteRateChange,
  listRateChanges,
  type PaymentPlan,
  type RateChange,
} from "../api";
import { errorMessage } from "../errors";
import { MODE_TEXT } from "../loanModes";
import { formatDate } from "../planDates";
import { formatRate, parseRate } from "../rates";
import { toDateInput } from "../transactionGroups";
import RatePreview from "./RatePreview";
import "./Planner.css";
import "./Transactions.css";

type RateDialogProps = {
  plan: PaymentPlan;
  onClose: () => void;
  // Called after every change so the page can reload the loan and its schedule.
  onChanged: () => Promise<void>;
};

type Loaded = { key: number; changes: RateChange[] };
type Failure = { key: number; message: string };

export default function RateDialog({ plan, onClose, onChanged }: RateDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const baseId = useId();
  const debt = plan.debt;

  const [reloads, setReloads] = useState(0);
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [effectiveDate, setEffectiveDate] = useState(() => toDateInput(new Date()));
  const [rate, setRate] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  useEffect(() => {
    let cancelled = false;
    listRateChanges(plan.id)
      .then((changes) => {
        if (!cancelled) setLoaded({ key: reloads, changes });
      })
      .catch((requestError: unknown) => {
        if (!cancelled) {
          setFailure({
            key: reloads,
            message: errorMessage(requestError, "Could not load the rate history."),
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [plan.id, reloads]);

  function close() {
    dialogRef.current?.close();
  }

  function handleBackdropClick(event: MouseEvent<HTMLDialogElement>) {
    if (event.target === event.currentTarget) close();
  }

  async function afterChange() {
    setReloads((count) => count + 1);
    await onChanged();
  }

  async function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const rateBp = parseRate(rate);
    if (rateBp === null) {
      setError("Enter the new yearly rate from 0 to 100, like 13.5.");
      return;
    }
    if (!effectiveDate) {
      setError("Choose the date the new rate starts.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await addRateChange(plan.id, { effective_date: effectiveDate, rate_bp: rateBp });
      setRate("");
      await afterChange();
    } catch (requestError) {
      setError(errorMessage(requestError, "Could not record the rate change."));
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(change: RateChange) {
    setBusy(true);
    setError("");
    try {
      await deleteRateChange(plan.id, change.id);
      await afterChange();
    } catch (requestError) {
      setError(errorMessage(requestError, "Could not remove that rate change."));
    } finally {
      setBusy(false);
    }
  }

  const changes = loaded?.changes ?? [];
  const loading = loaded === null && failure === null;
  const loadError = loaded === null && failure !== null ? failure.message : "";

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
            Interest rate: {plan.name}
          </h2>
          {debt && (
            <p className="pp-hint">
              Today the rate is <strong>{formatRate(debt.rate_bp)}</strong>.{" "}
              {MODE_TEXT[debt.instalment_mode].detail}
            </p>
          )}
        </div>

        <div>
          <h3 className="pp-subheading">History</h3>
          {loading && <p className="pp-hint">Loading…</p>}
          {loadError && (
            <p className="tx-error" role="alert">
              {loadError}
            </p>
          )}
          {debt && !loading && (
            <ul className="pp-rate-list">
              <li className="pp-rate-item">
                <span>
                  <strong>{formatRate(debt.starting_rate_bp)}</strong> from the first payment
                  ({formatDate(plan.start_date)})
                </span>
              </li>
              {changes.map((change) => (
                <li key={change.id} className="pp-rate-item">
                  <span>
                    <strong>{formatRate(change.rate_bp)}</strong> from{" "}
                    {formatDate(change.effective_date)}
                  </span>
                  <button
                    className="tx-action tx-action-danger"
                    type="button"
                    disabled={busy}
                    aria-label={`Remove the rate change on ${formatDate(change.effective_date)}`}
                    onClick={() => void handleDelete(change)}
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <form onSubmit={handleAdd}>
          <h3 className="pp-subheading">Record a new rate</h3>
          <div className="tx-field-row">
            <div className="tx-field">
              <label className="tx-field-label" htmlFor={`${baseId}-date`}>
                Starts on
              </label>
              <input
                id={`${baseId}-date`}
                className="tx-input"
                type="date"
                value={effectiveDate}
                disabled={busy}
                onChange={(event) => setEffectiveDate(event.target.value)}
              />
            </div>
            <div className="tx-field">
              <label className="tx-field-label" htmlFor={`${baseId}-rate`}>
                New rate per year (%)
              </label>
              <input
                id={`${baseId}-rate`}
                className="tx-input"
                inputMode="decimal"
                placeholder="13.5"
                autoComplete="off"
                value={rate}
                disabled={busy}
                onChange={(event) => setRate(event.target.value)}
              />
            </div>
          </div>
          <RatePreview planId={plan.id} rateBp={parseRate(rate)} fromDate={effectiveDate} />
          {error && (
            <p className="tx-error" role="alert">
              {error}
            </p>
          )}
          <div className="tx-dialog-footer">
            <button className="tx-button tx-button-quiet" type="button" onClick={close}>
              Done
            </button>
            <button className="tx-button" type="submit" disabled={busy}>
              {busy ? "Saving…" : "Record rate"}
            </button>
          </div>
        </form>
      </div>
    </dialog>
  );
}