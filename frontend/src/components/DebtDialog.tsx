// frontend/src/components/DebtDialog.tsx
import { useEffect, useId, useRef, useState, type FormEvent, type MouseEvent } from "react";

import {
  previewDebt,
  type Category,
  type DebtInput,
  type DebtPreview,
  type InstalmentMode,
  type PaymentPlan,
} from "../api";
import { groupCategoryOptions } from "../categoryOptions";
import { errorMessage } from "../errors";
import { centsToInput, formatRand, parseRand } from "../money";
import { MODE_TEXT } from "../loanModes";
import { formatRate, formatTerm, parseRate, rateToInput } from "../rates";
import { toDateInput } from "../transactionGroups";
import "./Planner.css";
import "./Transactions.css";

type DebtDialogProps = {
  // Present when editing a loan; absent when adding one.
  plan?: PaymentPlan;
  categories: Category[];
  onClose: () => void;
  // Everything when adding. Only what changed when editing.
  onSave: (changes: Partial<DebtInput>) => Promise<void>;
};

type PreviewState = { key: string; result: DebtPreview | null };

export default function DebtDialog({ plan, categories, onClose, onSave }: DebtDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const baseId = useId();
  const debt = plan?.debt ?? null;

  const [name, setName] = useState(plan?.name ?? "");
  const [categoryId, setCategoryId] = useState<number | null>(plan?.category_id ?? null);
  const [principal, setPrincipal] = useState(debt ? centsToInput(debt.principal_cents) : "");
  const [rate, setRate] = useState(debt ? rateToInput(debt.starting_rate_bp) : "");
  const [term, setTerm] = useState(debt ? String(debt.term_months) : "");
  const [firstPayment, setFirstPayment] = useState(
    () => plan?.start_date ?? toDateInput(new Date()),
  );
  const [mode, setMode] = useState<InstalmentMode>(debt?.instalment_mode ?? "keep_end_date");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  const principalCents = parseRand(principal);
  const rateBp = parseRate(rate);
  const termMonths = /^\d{1,3}$/.test(term.trim()) ? Number(term) : null;
  const termValid = termMonths !== null && termMonths >= 1 && termMonths <= 600;
  const ready = principalCents !== null && rateBp !== null && termValid;

  // The preview is worked out by the server (same maths as a saved loan). It is
  // keyed by its inputs, so a stale answer is never shown for different numbers.
  const previewKey = ready ? `${principalCents}:${rateBp}:${termMonths}` : "";
  const [preview, setPreview] = useState<PreviewState | null>(null);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      previewDebt(principalCents, rateBp, termMonths as number)
        .then((result) => {
          if (!cancelled) setPreview({ key: previewKey, result });
        })
        .catch(() => {
          if (!cancelled) setPreview({ key: previewKey, result: null });
        });
    }, 300);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [ready, principalCents, rateBp, termMonths, previewKey]);

  const shownPreview = preview?.key === previewKey ? preview.result : null;
  const calculating = ready && preview?.key !== previewKey;

  // Loan terms lock once a payment is recorded (the server enforces this too).
  const locked = (plan?.stats.payments_completed ?? 0) > 0;

  function close() {
    dialogRef.current?.close();
  }

  function handleBackdropClick(event: MouseEvent<HTMLDialogElement>) {
    if (event.target === event.currentTarget) close();
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmed = name.trim();
    if (!trimmed) {
      setError("Enter a name, like Car loan.");
      return;
    }
    if (categoryId === null) {
      setError("Choose a category from the Debt section. Payments are recorded there.");
      return;
    }
    if (principalCents === null) {
      setError("Enter the amount borrowed, like 100000.00.");
      return;
    }
    if (rateBp === null) {
      setError("Enter the yearly interest rate from 0 to 100, like 11.75.");
      return;
    }
    if (!termValid || termMonths === null) {
      setError("Enter the term as a number of months from 1 to 600.");
      return;
    }
    if (!firstPayment) {
      setError("Choose the date of the first payment.");
      return;
    }

    const full: DebtInput = {
      name: trimmed,
      category_id: categoryId,
      principal_cents: principalCents,
      rate_bp: rateBp,
      term_months: termMonths,
      first_payment_date: firstPayment,
      instalment_mode: mode,
    };

    let changes: Partial<DebtInput> = full;
    if (plan && debt) {
      changes = {};
      if (trimmed !== plan.name) changes.name = trimmed;
      if (categoryId !== plan.category_id) changes.category_id = categoryId;
      if (principalCents !== debt.principal_cents) changes.principal_cents = principalCents;
      if (rateBp !== debt.starting_rate_bp) changes.rate_bp = rateBp;
      if (termMonths !== debt.term_months) changes.term_months = termMonths;
      if (firstPayment !== plan.start_date) changes.first_payment_date = firstPayment;
      if (mode !== debt.instalment_mode) changes.instalment_mode = mode;
      if (Object.keys(changes).length === 0) {
        close();
        return;
      }
    }

    setBusy(true);
    setError("");
    try {
      await onSave(changes);
      close();
    } catch (requestError) {
      setError(errorMessage(requestError, "Could not save. Please try again."));
      setBusy(false);
    }
  }

  const groups = groupCategoryOptions(
    categories,
    (category) =>
      category.classification === "debt" &&
      (!category.is_archived || category.id === plan?.category_id),
  );
  const options = groups.flatMap((group) => group.options);

  return (
    <dialog
      ref={dialogRef}
      className="tx-dialog"
      aria-labelledby={`${baseId}-title`}
      onClose={onClose}
      onClick={handleBackdropClick}
    >
      <form className="tx-dialog-body" onSubmit={handleSubmit}>
        <h2 className="tx-dialog-title" id={`${baseId}-title`}>
          {plan ? "Edit loan" : "Add loan"}
        </h2>

        <div className="tx-field">
          <label className="tx-field-label" htmlFor={`${baseId}-name`}>
            Name
          </label>
          <input
            id={`${baseId}-name`}
            className="tx-input"
            maxLength={100}
            placeholder="Car loan"
            value={name}
            disabled={busy}
            onChange={(event) => setName(event.target.value)}
          />
        </div>

        <div className="tx-field">
          <label className="tx-field-label" htmlFor={`${baseId}-category`}>
            Category
          </label>
          {options.length === 0 ? (
            <p className="pp-hint">
              You have no Debt categories yet. Add one on the Categories page first.
            </p>
          ) : (
            <select
              id={`${baseId}-category`}
              className="tx-input"
              value={categoryId ?? ""}
              disabled={busy}
              onChange={(event) =>
                setCategoryId(event.target.value === "" ? null : Number(event.target.value))
              }
            >
              <option value="">Choose a category…</option>
              {options.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.label}
                </option>
              ))}
            </select>
          )}
        </div>

        {locked && (
          <p className="pp-hint">
            Payments are already recorded, so the amount, rate, term and first payment are fixed.
            Use <strong>Rate</strong> on the loan to record a new interest rate.
          </p>
        )}

        <div className="tx-field-row">
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-principal`}>
              Amount borrowed (R)
            </label>
            <input
              id={`${baseId}-principal`}
              className="tx-input"
              inputMode="decimal"
              placeholder="100000.00"
              autoComplete="off"
              value={principal}
              disabled={busy || locked}
              onChange={(event) => setPrincipal(event.target.value)}
            />
          </div>
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-rate`}>
              Interest per year (%)
            </label>
            <input
              id={`${baseId}-rate`}
              className="tx-input"
              inputMode="decimal"
              placeholder="11.75"
              autoComplete="off"
              value={rate}
              disabled={busy || locked}
              onChange={(event) => setRate(event.target.value)}
            />
          </div>
        </div>

        <div className="tx-field-row">
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-term`}>
              Term (months)
            </label>
            <input
              id={`${baseId}-term`}
              className="tx-input"
              inputMode="numeric"
              placeholder="240"
              autoComplete="off"
              value={term}
              disabled={busy || locked}
              onChange={(event) => setTerm(event.target.value)}
            />
            {termValid && termMonths !== null && termMonths % 12 === 0 && (
              <span className="pp-hint">{formatTerm(termMonths)}</span>
            )}
          </div>
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-first`}>
              First payment
            </label>
            <input
              id={`${baseId}-first`}
              className="tx-input"
              type="date"
              value={firstPayment}
              disabled={busy || locked}
              onChange={(event) => setFirstPayment(event.target.value)}
            />
          </div>
        </div>

        <div className="pp-preview" aria-live="polite">
          {!ready && <span>Fill in the amount, rate and term to see the monthly payment.</span>}
          {calculating && <span>Working it out…</span>}
          {shownPreview && principalCents !== null && rateBp !== null && termMonths !== null && (
            <>
              <strong className="pp-preview-amount">
                {formatRand(shownPreview.instalment_cents)} a month
              </strong>
              <span>
                {formatRate(rateBp)} over {formatTerm(termMonths)}. Total interest{" "}
                {formatRand(shownPreview.total_interest_cents)}, total repaid{" "}
                {formatRand(shownPreview.total_paid_cents)}.
              </span>
            </>
          )}
          {ready && preview?.key === previewKey && preview.result === null && (
            <span>Could not work that out right now. You can still save.</span>
          )}
        </div>

        <details className="pp-advanced">
          <summary>Repayment options</summary>
          <div className="tx-direction" role="group" aria-label="When the rate changes">
            {(Object.keys(MODE_TEXT) as InstalmentMode[]).map((value) => (
              <button
                key={value}
                className="tx-direction-button"
                type="button"
                aria-pressed={mode === value}
                disabled={busy}
                onClick={() => setMode(value)}
              >
                {MODE_TEXT[value].title}
              </button>
            ))}
          </div>
          <p className="pp-hint">{MODE_TEXT[mode].detail}</p>
        </details>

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
            {busy ? "Saving…" : plan ? "Save changes" : "Add loan"}
          </button>
        </div>
      </form>
    </dialog>
  );
}