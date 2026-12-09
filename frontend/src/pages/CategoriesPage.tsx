import { useEffect, useState } from "react";

import {
  ApiError,
  createCategory,
  listCategories,
  renameCategory,
  type Category,
  type Classification,
} from "../api";
import CategorySection from "../components/CategorySection";
import { useLocalStorageState } from "../hooks/useLocalStorageState";
import "./CategoriesPage.css";

const SECTIONS: { classification: Classification; label: string }[] = [
  { classification: "income", label: "Income" },
  { classification: "expense", label: "Expenses" },
  { classification: "debt", label: "Debt" },
  { classification: "investment", label: "Investments" },
];

const DEFAULT_EXPANDED: Record<Classification, boolean> = {
  income: true,
  expense: true,
  debt: false,
  investment: false,
};

type Status = "loading" | "ready" | "error";

export default function CategoriesPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [status, setStatus] = useState<Status>("loading");
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [saved, setSaved] = useLocalStorageState<Partial<Record<Classification, boolean>>>(
    "ledgewise.categories.expanded",
    {},
  );

  // Saved choices win; anything not chosen yet uses the default.
  const expanded = { ...DEFAULT_EXPANDED, ...saved };

  useEffect(() => {
    let cancelled = false;

    listCategories()
      .then((data) => {
        if (cancelled) return;
        setCategories(data);
        setStatus("ready");
      })
      .catch((requestError: unknown) => {
        if (cancelled) return;
        setError(
          requestError instanceof ApiError
            ? requestError.message
            : "Could not reach the server. Check that the API is running.",
        );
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

  function toggle(classification: Classification) {
    setSaved({ ...saved, [classification]: !expanded[classification] });
  }

  async function handleCreate(classification: Classification, name: string) {
    const created = await createCategory({ name, classification });
    setCategories((current) => [...current, created]);
  }

  async function handleRename(id: number, name: string) {
    const updated = await renameCategory(id, name);
    setCategories((current) => current.map((item) => (item.id === id ? updated : item)));
  }

  return (
    <>
      <header className="categories-header">
        <h1 className="categories-title">Categories</h1>
        <p className="categories-description">
          Organise your money into Income, Expenses, Debt and Investments.
        </p>
      </header>

      {status === "loading" && <p className="categories-message">Loading categories…</p>}

      {status === "error" && (
        <div className="categories-message" role="alert">
          <p>{error}</p>
          <button className="cat-button" type="button" onClick={retry}>
            Try again
          </button>
        </div>
      )}

      {status === "ready" &&
        SECTIONS.map(({ classification, label }) => (
          <CategorySection
            key={classification}
            label={label}
            categories={categories.filter(
              (item) => item.classification === classification && item.parent_id === null,
            )}
            expanded={expanded[classification]}
            onToggle={() => toggle(classification)}
            onCreate={(name) => handleCreate(classification, name)}
            onRename={handleRename}
          />
        ))}
    </>
  );
}