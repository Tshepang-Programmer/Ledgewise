// frontend/src/components/ExtraPaymentDialog.tsx
import { useEffect, useId, useRef, useState, type MouseEvent } from "react";

import {
  projectExtraPayment,
  type ExtraPaymentOutcome,
  type ExtraPaymentProjection,
  type PaymentPlan,
} from "../api";
import { errorMessage } from "../errors";
import { formatRand, parseRand } from "../money";
import { formatDate } from "../planDates";
import "./ExtraPayment.css";
import "./Planner.css";
import "./Transactions.css";

type ExtraPaymentDialogProps = {
  plan: PaymentPlan;
  onClose: () => void;
};

type Kind = "once" | "monthly";
type Loaded = { key: string; projection: ExtraPaymentProjection };
type Failure = { key: string; message: string };

const DEBOUNCE_MS = 400;

function savedText(outcome: ExtraPaymentOutcome): string {
  const months = outcome.months_saved;
  if (outcome.key === "lower_instalment") return "Same end date";
  if (months <= 0) return "No change to the end date";
  return `${months} ${months === 1 ? "month" : "months"} sooner`;
}

export default function ExtraPaymentDialog({ plan, onClose }: ExtraPaymentDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const baseId = useId();

  const [kind, setKind] = useState<Kind>("once");
  const [amount, setAmount] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);

  const cents = parseRand(amount);
  // Everything the answer depends on. A result only counts if its key matches.
  const key = cents === null ? "" : `${kind}|${cents}|${fromDate}`;

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  useEffect(() => {
    if (cents === null) return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      projectExtraPayment(plan.id, cents, kind, fromDate)
        .then((projection) => {
          if (!cancelled) setLoaded({ key, projection });
        })
        .catch((requestError: unknown) => {
          if (!cancelled) {
            setFailure({
              key,
              message: errorMessage(requestError, "Could not work that out."),
            });
          }
        });
    }, DEBOUNCE_MS);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [plan.id, cents, kind, fromDate, key]);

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
            What if I pay extra? {plan.name}
          </h2>
          <p className="pp-hint">
            Try an amount and see what it does. Nothing is saved or paid from here.
          </p>
        </div>

        <div className="ep-kind" role="group" aria-label="How often">
          <button
            type="button"
            className={kind === "once" ? "ep-kind-btn ep-kind-active" : "ep-kind-btn"}
            aria-pressed={kind === "once"}
            onClick={() => setKind("once")}
          >
            Once
          </button>
          <button
            type="button"
            className={kind === "monthly" ? "ep-kind-btn ep-kind-active" : "ep-kind-btn"}
            aria-pressed={kind === "monthly"}
            onClick={() => setKind("monthly")}
          >
            Every month
          </button>
        </div>

        <div className="tx-field-row">
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-amount`}>
              {kind === "once" ? "Extra amount" : "Extra each month"}
            </label>
            <input
              id={`${baseId}-amount`}
              className="tx-input"
              inputMode="decimal"
              placeholder="5000"
              autoComplete="off"
              autoFocus
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
            />
          </div>
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-from`}>
              Starting from (optional)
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
            Enter an amount like 5000 or 5000.50.
          </p>
        )}
        {failed && (
          <p className="tx-error" role="alert">
            {failed}
          </p>
        )}
        {waiting && <p className="pp-hint">Working it out…</p>}
        {key === "" && !typedBadly && (
          <p className="pp-hint">Type an amount to see the difference.</p>
        )}

        {projection && (
          <div aria-live="polite">
            <p className="pp-hint">
              Extra starts with the payment due {formatDate(projection.from_date)}.
            </p>
            <div className="ep-cards">
              <OutcomeCard outcome={projection.baseline} muted label="As planned" />
              {projection.outcomes.map((outcome) => (
                <OutcomeCard key={outcome.key} outcome={outcome} label={outcome.title} />
              ))}
            </div>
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

function OutcomeCard({
  outcome,
  label,
  muted = false,
}: {
  outcome: ExtraPaymentOutcome;
  label: string;
  muted?: boolean;
}) {
  return (
    <section className={muted ? "ep-card ep-card-muted" : "ep-card"}>
      <h3 className="ep-card-title">{label}</h3>
      {!muted && <p className="ep-badge">{savedText(outcome)}</p>}
      <dl className="ep-facts">
        <dt>Paid off</dt>
        <dd>{outcome.payoff_date ? formatDate(outcome.payoff_date) : "Never"}</dd>
        <dt>Payments left</dt>
        <dd>{outcome.payments_remaining}</dd>
        <dt>Instalment</dt>
        <dd>{formatRand(outcome.instalment_cents)}</dd>
        <dt>Interest still to pay</dt>
        <dd>{formatRand(outcome.interest_to_come_cents)}</dd>
      </dl>
      {!muted && (
        <p className="ep-saving">
          Saves <strong>{formatRand(outcome.interest_saved_cents)}</strong> in interest
        </p>
      )}
    </section>
  );
}