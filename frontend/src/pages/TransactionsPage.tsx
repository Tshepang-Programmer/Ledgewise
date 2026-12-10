// frontend/src/pages/TransactionsPage.tsx
import { useEffect, useMemo, useState } from "react";

import {
  createTransaction,
  deleteTransaction,
  listCategories,
  listTransactions,
  updateTransaction,
  type Category,
  type Transaction,
  type TransactionInput,
} from "../api";
import TransactionDialog from "../components/TransactionDialog";
import TransactionRow from "../components/TransactionRow";
import { errorMessage } from "../errors";
import { groupByDay } from "../transactionGroups";
import "./TransactionsPage.css";

type Status = "loading" | "ready" | "error";
type DialogState = { transaction?: Transaction } | null;

export default function TransactionsPage() {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [status, setStatus] = useState<Status>("loading");
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [dialog, setDialog] = useState<DialogState>(null);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let cancelled = false;

    Promise.all([listTransactions(), listCategories()])
      .then(([transactionData, categoryData]) => {
        if (cancelled) return;
        setTransactions(transactionData);
        setCategories(categoryData);
        setStatus("ready");
      })
      .catch((requestError: unknown) => {
        if (cancelled) return;
        setError(errorMessage(requestError, "Could not reach the server. Check that the API is running."));
        setStatus("error");
      });

    return () => {
      cancelled = true;
    };
  }, [attempt]);

  function retry() {
    setStatus("loading");
    setAttempt((count) => count + 1);
  }

  const categoriesById = useMemo(
    () => new Map(categories.map((category) => [category.id, category])),
    [categories],
  );
  const groups = useMemo(() => groupByDay(transactions), [transactions]);

  // The server decides the order (newest first), so reload instead of patching.
  async function refreshList() {
    setTransactions(await listTransactions());
  }

  async function handleSave(changes: Partial<TransactionInput>) {
    if (dialog?.transaction) {
      await updateTransaction(dialog.transaction.id, changes);
      setNotice("Transaction updated.");
    } else {
      // Adding sends every field, so the changes object is complete here.
      await createTransaction(changes as TransactionInput);
      setNotice("Transaction added.");
    }
    await refreshList();
  }

  async function handleDelete(transaction: Transaction) {
    await deleteTransaction(transaction.id);
    setTransactions((current) => current.filter((item) => item.id !== transaction.id));
    setNotice("Transaction deleted.");
  }

  return (
    <>
      <header className="transactions-header">
        <div>
          <h1 className="transactions-title">Transactions</h1>
          <p className="transactions-description">Money in and money out, newest first.</p>
        </div>
        <button className="tx-button" type="button" onClick={() => setDialog({})}>
          + Add transaction
        </button>
      </header>

      {notice && (
        <div className="transactions-notice" role="status">
          <span className="transactions-notice-text">{notice}</span>
          <button className="tx-action" type="button" onClick={() => setNotice("")}>
            Dismiss
          </button>
        </div>
      )}

      {status === "loading" && <p className="transactions-message">Loading transactions…</p>}

      {status === "error" && (
        <div className="transactions-message" role="alert">
          <p>{error}</p>
          <button className="tx-button" type="button" onClick={retry}>
            Try again
          </button>
        </div>
      )}

      {status === "ready" && transactions.length === 0 && (
        <div className="transactions-empty">
          <p className="transactions-empty-title">No transactions yet</p>
          <p className="transactions-empty-text">Add your first one to start tracking.</p>
          <button className="tx-button" type="button" onClick={() => setDialog({})}>
            + Add transaction
          </button>
        </div>
      )}

      {status === "ready" &&
        groups.map((group) => (
          <section key={group.date} className="tx-group" aria-label={group.label}>
            <h2 className="tx-group-heading">{group.label}</h2>
            <div className="tx-list">
              {group.items.map((transaction) => (
                <TransactionRow
                  key={transaction.id}
                  transaction={transaction}
                  category={
                    transaction.category_id === null
                      ? undefined
                      : categoriesById.get(transaction.category_id)
                  }
                  onEdit={(item) => setDialog({ transaction: item })}
                  onDelete={handleDelete}
                />
              ))}
            </div>
          </section>
        ))}

      {dialog && (
        <TransactionDialog
          key={dialog.transaction?.id ?? "new"}
          transaction={dialog.transaction}
          categories={categories}
          onClose={() => setDialog(null)}
          onSave={handleSave}
        />
      )}
    </>
  );
}