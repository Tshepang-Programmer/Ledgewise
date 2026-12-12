// frontend/src/components/DeleteCategoryDialog.tsx
import { useEffect, useId, useRef, useState, type FormEvent, type MouseEvent } from "react";

import { getCategoryImpact, type Category, type TransactionChoice } from "../api";
import { errorMessage } from "../errors";
import "./DeleteCategoryDialog.css";

const CONFIRM_WORD = "DELETE";

type DeleteCategoryDialogProps = {
  category: Category;
  onClose: () => void;
  // `choice` is undefined when the category has no transactions.
  onConfirm: (category: Category, choice: TransactionChoice | undefined, count: number) => Promise<void>;
};

function plural(count: number): string {
  return `${count} ${count === 1 ? "transaction" : "transactions"}`;
}

export default function DeleteCategoryDialog({
  category,
  onClose,
  onConfirm,
}: DeleteCategoryDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const baseId = useId();

  // How many transactions would be affected. null until the API has answered.
  const [count, setCount] = useState<number | null>(null);
  const [loadError, setLoadError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [choice, setChoice] = useState<TransactionChoice>("keep");
  const [typed, setTyped] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  useEffect(() => {
    let cancelled = false;
    getCategoryImpact(category.id)
      .then((impact) => {
        if (!cancelled) setCount(impact.transaction_count);
      })
      .catch((requestError: unknown) => {
        if (!cancelled) {
          setLoadError(errorMessage(requestError, "Could not check this category. Please try again."));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [category.id, attempt]);

  function close() {
    dialogRef.current?.close();
  }

  function handleBackdropClick(event: MouseEvent<HTMLDialogElement>) {
    if (event.target === event.currentTarget && !busy) close();
  }

  function retry() {
    setLoadError("");
    setAttempt((value) => value + 1);
  }

  const hasTransactions = count !== null && count > 0;
  const deletingTransactions = hasTransactions && choice === "delete";
  const confirmed = !deletingTransactions || typed.trim() === CONFIRM_WORD;
  const canSubmit = count !== null && !busy && confirmed;

  let submitLabel = "Delete category";
  if (busy) submitLabel = "Deleting…";
  else if (deletingTransactions && count !== null) {
    submitLabel = `Delete category and ${plural(count)}`;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canSubmit || count === null) return;

    setBusy(true);
    setError("");
    try {
      await onConfirm(category, hasTransactions ? choice : undefined, count);
      close();
    } catch (requestError) {
      setError(errorMessage(requestError, "Could not delete. Please try again."));
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="del-dialog"
      aria-labelledby={`${baseId}-title`}
      onClose={onClose}
      onClick={handleBackdropClick}
    >
      <form className="del-dialog-body" onSubmit={handleSubmit}>
        <h2 className="del-dialog-title" id={`${baseId}-title`}>
          Delete “{category.name}”?
        </h2>

        {count === null && !loadError && <p className="del-text">Checking for transactions…</p>}

        {loadError && (
          <div role="alert">
            <p className="del-error">{loadError}</p>
            <button className="del-button del-button-quiet" type="button" onClick={retry}>
              Try again
            </button>
          </div>
        )}

        {count === 0 && (
          <p className="del-text">This category has no transactions. It will be deleted permanently, and this can’t be undone.</p>
        )}

        {hasTransactions && count !== null && (
          <>
            <p className="del-text">
              <strong>{plural(count)}</strong> {count === 1 ? "is" : "are"} filed under this category.
              What should happen to {count === 1 ? "it" : "them"}?
            </p>

            <fieldset className="del-choices" disabled={busy}>
              <legend className="del-visually-hidden">What to do with the transactions</legend>

              <label className="del-choice" data-selected={choice === "keep"}>
                <input
                  type="radio"
                  name={`${baseId}-choice`}
                  checked={choice === "keep"}
                  onChange={() => setChoice("keep")}
                />
                <span>
                  <span className="del-choice-title">Keep {count === 1 ? "it" : "them"}, uncategorised</span>
                  <span className="del-choice-text">
                    Only the category is deleted. Amounts, dates and descriptions stay as they are.
                  </span>
                </span>
              </label>

              <label className="del-choice del-choice-danger" data-selected={choice === "delete"}>
                <input
                  type="radio"
                  name={`${baseId}-choice`}
                  checked={choice === "delete"}
                  onChange={() => setChoice("delete")}
                />
                <span>
                  <span className="del-choice-title">Delete {count === 1 ? "it" : "them"} too</span>
                  <span className="del-choice-text">
                    {plural(count)} will be permanently deleted. This can’t be undone.
                  </span>
                </span>
              </label>
            </fieldset>

            {deletingTransactions && (
              <div className="del-confirm">
                <label className="del-confirm-label" htmlFor={`${baseId}-typed`}>
                  Type <strong>{CONFIRM_WORD}</strong> to confirm
                </label>
                <input
                  id={`${baseId}-typed`}
                  className="del-input"
                  autoComplete="off"
                  value={typed}
                  disabled={busy}
                  onChange={(event) => setTyped(event.target.value)}
                />
              </div>
            )}
          </>
        )}

        {error && (
          <p className="del-error" role="alert">
            {error}
          </p>
        )}

        <div className="del-footer">
          <button className="del-button del-button-quiet" type="button" onClick={close} disabled={busy}>
            Cancel
          </button>
          <button className="del-button del-button-danger" type="submit" disabled={!canSubmit}>
            {submitLabel}
          </button>
        </div>
      </form>
    </dialog>
  );
}

