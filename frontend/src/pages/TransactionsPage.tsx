// frontend/src/pages/TransactionsPage.tsx
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";

import {
  createTransaction,
  deleteTransaction,
  listCategories,
  listTransactions,
  updateTransaction,
  type Category,
  type Transaction,
  type TransactionFilters,
  type TransactionInput,
} from "../api";
import TransactionDialog from "../components/TransactionDialog";
import TransactionFilterBar, { type FilterValues } from "../components/TransactionFilterBar";
import TransactionRow from "../components/TransactionRow";
import { errorMessage } from "../errors";
import { groupByDay } from "../transactionGroups";
import "./TransactionsPage.css";

const PAGE_SIZE = 50;
const MAX_REFRESH = 200; // the API's largest page

type Failure = { key: string; message: string };
type DialogState = { transaction?: Transaction } | null;

// The filters live in the URL (?q=...&from=...), so Back, refresh and
// bookmarks keep them. Names here are the URL's names.
const FILTER_KEYS = ["from", "to", "category", "direction"] as const;

export default function TransactionsPage() {
  const [searchParams, setSearchParams] = useSearchParams();

  const q = searchParams.get("q") ?? "";
  const values: FilterValues = {
    from: searchParams.get("from") ?? "",
    to: searchParams.get("to") ?? "",
    category: searchParams.get("category") ?? "",
    direction: searchParams.get("direction") ?? "",
  };
  const hasFilters = q !== "" || FILTER_KEYS.some((key) => values[key] !== "");

  const filters: TransactionFilters = {
    q: q || undefined,
    from: values.from || undefined,
    to: values.to || undefined,
    category: values.category || undefined,
    direction: values.direction === "in" || values.direction === "out" ? values.direction : undefined,
  };
  // A stable text form of the filters: when it changes, the list reloads.
  const filterKey = JSON.stringify(filters);

  const [items, setItems] = useState<Transaction[]>([]);
  const [total, setTotal] = useState(0);
  const [categories, setCategories] = useState<Category[] | null>(null);
  const [attempt, setAttempt] = useState(0);
  // Each load is identified by its filters plus the retry count. Loading and
  // error are derived by comparing against this key, so no effect has to set
  // "loading" before it starts.
  const requestKey = `${attempt}:${filterKey}`;
  const [loadedKey, setLoadedKey] = useState("");
  const [failure, setFailure] = useState<Failure | null>(null);
  const [categoryError, setCategoryError] = useState("");
  const [dialog, setDialog] = useState<DialogState>(null);
  const [notice, setNotice] = useState("");
  const [searchText, setSearchText] = useState(q);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreFailure, setLoadMoreFailure] = useState<Failure | null>(null);

  // The newest filterKey, so a slow "load more" for old filters can be ignored.
  const currentKey = useRef(filterKey);
  useEffect(() => {
    currentKey.current = filterKey;
  }, [filterKey]);

  // Categories: loaded once (and again on Try again).
  useEffect(() => {
    let cancelled = false;
    listCategories()
      .then((data) => {
        if (!cancelled) setCategories(data);
      })
      .catch((requestError: unknown) => {
        if (cancelled) return;
        setCategoryError(
          errorMessage(requestError, "Could not reach the server. Check that the API is running."),
        );
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  // The first page, whenever the filters (or the retry count) change.
  useEffect(() => {
    let cancelled = false;

    listTransactions(JSON.parse(filterKey) as TransactionFilters, 0, PAGE_SIZE)
      .then((page) => {
        if (cancelled) return;
        setItems(page.items);
        setTotal(page.total);
        setLoadedKey(requestKey);
      })
      .catch((requestError: unknown) => {
        if (cancelled) return;
        setFailure({
          key: requestKey,
          message: errorMessage(
            requestError,
            "Could not reach the server. Check that the API is running.",
          ),
        });
      });

    return () => {
      cancelled = true;
    };
  }, [filterKey, requestKey]);

  // Typing in the search box updates the URL after a short pause, not on every key.
  useEffect(() => {
    const trimmed = searchText.trim();
    if (trimmed === q) return;
    const timer = setTimeout(() => {
      setSearchParams(
        (current) => {
          const next = new URLSearchParams(current);
          if (trimmed) next.set("q", trimmed);
          else next.delete("q");
          return next;
        },
        { replace: true },
      );
    }, 300);
    return () => clearTimeout(timer);
  }, [searchText, q, setSearchParams]);

  const handleFilterChange = useCallback(
    (name: keyof FilterValues, value: string) => {
      setSearchParams(
        (current) => {
          const next = new URLSearchParams(current);
          if (value) next.set(name, value);
          else next.delete(name);
          return next;
        },
        { replace: true },
      );
    },
    [setSearchParams],
  );

  function clearFilters() {
    setSearchText("");
    setSearchParams({}, { replace: true });
  }

  function retry() {
    setCategoryError("");
    setAttempt((count) => count + 1);
  }

  const categoriesById = useMemo(
    () => new Map((categories ?? []).map((category) => [category.id, category])),
    [categories],
  );
  const groups = useMemo(() => groupByDay(items), [items]);

  // After an add, edit or delete, reload what is already on screen (up to the
  // API's largest page) so the list doesn't jump back to the top.
  async function refreshList() {
    const size = Math.min(Math.max(items.length, PAGE_SIZE), MAX_REFRESH);
    const page = await listTransactions(filters, 0, size);
    setItems(page.items);
    setTotal(page.total);
  }

  async function loadMore() {
    const key = filterKey;
    setLoadingMore(true);
    setLoadMoreFailure(null);
    try {
      const page = await listTransactions(filters, items.length, PAGE_SIZE);
      if (currentKey.current !== key) return; // the filters changed meanwhile
      setItems((current) => {
        const known = new Set(current.map((item) => item.id));
        return [...current, ...page.items.filter((item) => !known.has(item.id))];
      });
      setTotal(page.total);
    } catch (requestError) {
      setLoadMoreFailure({
        key: requestKey,
        message: errorMessage(requestError, "Could not load more. Please try again."),
      });
    } finally {
      setLoadingMore(false);
    }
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
    setNotice("Transaction deleted.");
    await refreshList();
  }

  const errorText = categoryError || (failure?.key === requestKey ? failure.message : "");
  const loading = errorText === "" && (loadedKey !== requestKey || categories === null);
  const ready = errorText === "" && !loading;
  const loadMoreError = loadMoreFailure?.key === requestKey ? loadMoreFailure.message : "";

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

      <TransactionFilterBar
        searchText={searchText}
        values={values}
        categories={categories ?? []}
        onSearchText={setSearchText}
        onChange={handleFilterChange}
        onClear={clearFilters}
      />

      {notice && (
        <div className="transactions-notice" role="status">
          <span className="transactions-notice-text">{notice}</span>
          <button className="tx-action" type="button" onClick={() => setNotice("")}>
            Dismiss
          </button>
        </div>
      )}

      {loading && <p className="transactions-message">Loading transactions…</p>}

      {errorText !== "" && (
        <div className="transactions-message" role="alert">
          <p>{errorText}</p>
          <button className="tx-button" type="button" onClick={retry}>
            Try again
          </button>
        </div>
      )}

      {ready && total === 0 && !hasFilters && (
        <div className="transactions-empty">
          <p className="transactions-empty-title">No transactions yet</p>
          <p className="transactions-empty-text">Add your first one to start tracking.</p>
          <button className="tx-button" type="button" onClick={() => setDialog({})}>
            + Add transaction
          </button>
        </div>
      )}

      {ready && total === 0 && hasFilters && (
        <div className="transactions-empty">
          <p className="transactions-empty-title">No transactions match these filters</p>
          <button className="tx-button tx-button-quiet" type="button" onClick={clearFilters}>
            Clear filters
          </button>
        </div>
      )}

      {ready && total > 0 && (
        <p className="transactions-count" role="status">
          {hasFilters || items.length < total
            ? `Showing ${items.length} of ${total}`
            : `${total} ${total === 1 ? "transaction" : "transactions"}`}
        </p>
      )}

      {ready &&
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

      {ready && items.length < total && (
        <div className="transactions-more">
          {loadMoreError && (
            <p className="tx-error" role="alert">
              {loadMoreError}
            </p>
          )}
          <button
            className="tx-button tx-button-quiet"
            type="button"
            disabled={loadingMore}
            onClick={() => void loadMore()}
          >
            {loadingMore ? "Loading…" : `Load more (${total - items.length} left)`}
          </button>
        </div>
      )}

      {dialog && categories && (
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