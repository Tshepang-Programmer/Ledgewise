// frontend/src/components/PlanDialog.tsx
import { useEffect, useId, useRef, useState, type FormEvent, type MouseEvent } from "react";

import type { Category, Frequency, PaymentPlan, PlanInput } from "../api";
import { groupCategoryOptions } from "../categoryOptions";
import { errorMessage } from "../errors";
import { centsToInput, parseRand } from "../money";
import { FREQUENCIES, FREQUENCY_LABELS } from "../planDates";
import { toDateInput } from "../transactionGroups";
import "./Transactions.css";

type PlanKind = "bill" | "investment";

type PlanDialogProps = {
  // Present when editing; absent when adding.
  plan?: PaymentPlan;
  // A bill or an investment contribution. Fixed once the plan exists.
  kind: PlanKind;
  categories: Category[];
  onClose: () => void;
  onSave: (changes: Partial<PlanInput>) => Promise<void>;
};

export default function PlanDialog({ plan, kind, categories, onClose, onSave }: PlanDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const baseId = useId();

  const [name, setName] = useState(plan?.name ?? "");
  const [amount, setAmount] = useState(plan ? centsToInput(plan.amount_cents) : "");
  const [frequency, setFrequency] = useState<Frequency>(plan?.frequency ?? "monthly");
  // A function, so "today" is worked out once when the dialog opens.
  const [startDate, setStartDate] = useState(() => plan?.start_date ?? toDateInput(new Date()));
  const [endDate, setEndDate] = useState(plan?.end_date ?? "");
  const [categoryId, setCategoryId] = useState<number | null>(plan?.category_id ?? null);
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

    const trimmed = name.trim();
    if (!trimmed) {
      setError(
        kind === "investment" ? "Enter a name, like Tax-free savings." : "Enter a name, like Rent.",
      );
      return;
    }
    const cents = parseRand(amount);
    if (cents === null) {
      setError("Enter an amount greater than zero, like 8500.00.");
      return;
    }
    if (categoryId === null) {
      setError("Choose a category. Paying it records it there.");
      return;
    }
    if (!startDate) {
      setError("Choose a start date.");
      return;
    }
    if (endDate && endDate < startDate) {
      setError("The end date can't be before the start date.");
      return;
    }

    const newEnd = endDate === "" ? null : endDate;
    const changes: Partial<PlanInput> = {};
    if (!plan) changes.plan_type = kind;
    if (!plan || trimmed !== plan.name) changes.name = trimmed;
    if (!plan || cents !== plan.amount_cents) changes.amount_cents = cents;
    if (!plan || frequency !== plan.frequency) changes.frequency = frequency;
    if (!plan || startDate !== plan.start_date) changes.start_date = startDate;
    if (!plan || newEnd !== plan.end_date) changes.end_date = newEnd;
    if (!plan || categoryId !== plan.category_id) changes.category_id = categoryId;

    if (plan && Object.keys(changes).length === 0) {
      close();
      return;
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

  // A bill comes from Expenses and an investment from Investments. An archived
  // category stays in the list only if this plan already uses it.
  const groups = groupCategoryOptions(
    categories,
    (category) =>
      category.classification === (kind === "investment" ? "investment" : "expense") &&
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
          {plan ? "Edit " : "Add "}
          {kind === "investment" ? "investment" : "bill"}
        </h2>

        <div className="tx-field">
          <label className="tx-field-label" htmlFor={`${baseId}-name`}>
            Name
          </label>
          <input
            id={`${baseId}-name`}
            className="tx-input"
            maxLength={100}
            placeholder={kind === "investment" ? "Tax-free savings" : "Rent"}
            value={name}
            disabled={busy}
            onChange={(event) => setName(event.target.value)}
          />
        </div>

        <div className="tx-field-row">
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-amount`}>
              Amount (R)
            </label>
            <input
              id={`${baseId}-amount`}
              className="tx-input"
              inputMode="decimal"
              placeholder="0.00"
              autoComplete="off"
              value={amount}
              disabled={busy}
              onChange={(event) => setAmount(event.target.value)}
            />
          </div>
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-frequency`}>
              Repeats
            </label>
            <select
              id={`${baseId}-frequency`}
              className="tx-input"
              value={frequency}
              disabled={busy}
              onChange={(event) => setFrequency(event.target.value as Frequency)}
            >
              {FREQUENCIES.map((value) => (
                <option key={value} value={value}>
                  {FREQUENCY_LABELS[value]}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="tx-field-row">
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-start`}>
              First due date
            </label>
            <input
              id={`${baseId}-start`}
              className="tx-input"
              type="date"
              value={startDate}
              disabled={busy}
              onChange={(event) => setStartDate(event.target.value)}
            />
          </div>
          <div className="tx-field">
            <label className="tx-field-label" htmlFor={`${baseId}-end`}>
              Ends <span className="tx-field-optional">(optional)</span>
            </label>
            <input
              id={`${baseId}-end`}
              className="tx-input"
              type="date"
              value={endDate}
              disabled={busy}
              onChange={(event) => setEndDate(event.target.value)}
            />
          </div>
        </div>

        <div className="tx-field">
          <label className="tx-field-label" htmlFor={`${baseId}-category`}>
            Category
          </label>
          {options.length === 0 ? (
            <p className="pp-hint">
              You have no {kind === "investment" ? "Investments" : "Expenses"} categories yet. Add
              one on the Categories page first.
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
            {busy ? "Saving…" : plan ? "Save changes" : `Add ${kind}`}
          </button>
        </div>
      </form>
    </dialog>
  );
}