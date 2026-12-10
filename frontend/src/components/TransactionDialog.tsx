// frontend/src/components/TransactionDialog.tsx
import { useEffect, useId, useRef, useState, type FormEvent, type MouseEvent } from "react";

import type { Category, Classification, Transaction, TransactionInput } from "../api";
import { CLASSIFICATION_LABELS } from "../categoryStyles";
import { errorMessage } from "../errors";
import { centsToInput, parseRand } from "../money";
import { toDateInput } from "../transactionGroups";
import "./Transactions.css";

type TransactionDialogProps = {
  // Present when editing; absent when adding.
  transaction?: Transaction;
  categories: Category[];
  onClose: () => void;
  onSave: (changes: Partial<TransactionInput>) => Promise<void>;
};

const SECTION_ORDER: Classification[] = ["income", "expense", "debt", "investment"];

type CategoryOption = { id: number; label: string };

// Active categories grouped by section, a subcategory shown as "Parent › Child".
// A transaction that already sits in an archived category keeps it as an option,
// otherwise the select could not show where it currently is.
function optionsFor(
  categories: Category[],
  currentId: number | null,
): { classification: Classification; options: CategoryOption[] }[] {
  const byId = new Map(categories.map((category) => [category.id, category]));
  const usable = categories.filter((category) => !category.is_archived || category.id === currentId);

  return SECTION_ORDER.map((classification) => {
    const inSection = usable
      .filter((category) => category.classification === classification)
      .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id);
    const options = inSection.map((category) => {
      const parent = category.parent_id === null ? undefined : byId.get(category.parent_id);
      const base = parent ? `${parent.name} › ${category.name}` : category.name;
      return { id: category.id, label: category.is_archived ? `${base} (archived)` : base };
    });
    return { classification, options };
  }).filter((group) => group.options.length > 0);
}

export default function TransactionDialog({
  transaction,
  categories,
  onClose,
  onSave,
}: TransactionDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const baseId = useId();

  const [direction, setDirection] = useState<"out" | "in">(
    transaction && transaction.amount_cents > 0 ? "in" : "out",
  );
  const [amount, setAmount] = useState(transaction ? centsToInput(transaction.amount_cents) : "");
  // A function, so "today" is worked out once when the dialog opens, not on every render.
  const [date, setDate] = useState(() => transaction?.occurred_on ?? toDateInput(new Date()));
  const [description, setDescription] = useState(transaction?.description ?? "");
  const [categoryId, setCategoryId] = useState<number | null>(transaction?.category_id ?? null);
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
      setError("Enter an amount greater than zero, like 125.50.");
      return;
    }
    const trimmed = description.trim();
    if (!trimmed) {
      setError("Enter a description.");
      return;
    }
    if (!date) {
      setError("Choose a date.");
      return;
    }

    // The person picks a direction and types a positive amount; the sign is
    // applied here, so a sign mistake can't come from typing "-" (D15).
    const signed = direction === "out" ? -cents : cents;

    const changes: Partial<TransactionInput> = {};
    if (!transaction || signed !== transaction.amount_cents) changes.amount_cents = signed;
    if (!transaction || date !== transaction.occurred_on) changes.occurred_on = date;
    if (!transaction || trimmed !== transaction.description) changes.description = trimmed;
    if (!transaction || categoryId !== transaction.category_id) changes.category_id = categoryId;

    if (transaction && Object.keys(changes).length === 0) {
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

  const groups = optionsFor(categories, transaction?.category_id ?? null);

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
          {transaction ? "Edit transaction" : "Add transaction"}
        </h2>

        <div className="tx-direction" role="group" aria-label="Type">
          <button
            className="tx-direction-button"
            type="button"
            aria-pressed={direction === "out"}
            disabled={busy}
            onClick={() => setDirection("out")}
          >
            Money out
          </button>
          <button
            className="tx-direction-button"
            type="button"
            aria-pressed={direction === "in"}
            disabled={busy}
            onClick={() => setDirection("in")}
          >
            Money in
          </button>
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
            <label className="tx-field-label" htmlFor={`${baseId}-date`}>
              Date
            </label>
            <input
              id={`${baseId}-date`}
              className="tx-input"
              type="date"
              value={date}
              disabled={busy}
              onChange={(event) => setDate(event.target.value)}
            />
          </div>
        </div>

        <div className="tx-field">
          <label className="tx-field-label" htmlFor={`${baseId}-description`}>
            Description
          </label>
          <input
            id={`${baseId}-description`}
            className="tx-input"
            maxLength={255}
            value={description}
            disabled={busy}
            onChange={(event) => setDescription(event.target.value)}
          />
        </div>

        <div className="tx-field">
          <label className="tx-field-label" htmlFor={`${baseId}-category`}>
            Category <span className="tx-field-optional">(optional)</span>
          </label>
          <select
            id={`${baseId}-category`}
            className="tx-input"
            value={categoryId ?? ""}
            disabled={busy}
            onChange={(event) =>
              setCategoryId(event.target.value === "" ? null : Number(event.target.value))
            }
          >
            <option value="">Uncategorised</option>
            {groups.map((group) => (
              <optgroup key={group.classification} label={CLASSIFICATION_LABELS[group.classification]}>
                {group.options.map((option) => (
                  <option key={option.id} value={option.id}>
                    {option.label}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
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
            {busy ? "Saving…" : transaction ? "Save changes" : "Add transaction"}
          </button>
        </div>
      </form>
    </dialog>
  );
}