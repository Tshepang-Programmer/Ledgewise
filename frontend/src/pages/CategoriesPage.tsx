import { useEffect, useState } from "react";

import {
  archiveCategory,
  createCategory,
  deleteCategory,
  listCategories,
  renameCategory,
  restoreCategory,
  type Category,
  type Classification,
} from "../api";
import { buildTree, type Filter } from "../categoryTree";
import CategorySection from "../components/CategorySection";
import { errorMessage } from "../errors";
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

const FILTERS: { value: Filter; label: string }[] = [
  { value: "active", label: "Active" },
  { value: "archived", label: "Archived" },
  { value: "all", label: "All" },
];

function isFilter(value: unknown): value is Filter {
  return FILTERS.some((filter) => filter.value === value);
}

type Status = "loading" | "ready" | "error";
type Notice = { message: string; undo?: () => Promise<void> };

export default function CategoriesPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [status, setStatus] = useState<Status>("loading");
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [saved, setSaved] = useLocalStorageState<Partial<Record<Classification, boolean>>>(
    "ledgewise.categories.expanded",
    {},
  );
  const [openParents, setOpenParents] = useLocalStorageState<number[]>(
    "ledgewise.categories.openParents",
    [],
  );
  const [savedFilter, setFilter] = useLocalStorageState<string>(
    "ledgewise.categories.filter",
    "active",
  );

  // Saved choices win; anything not chosen yet uses the default.
  const expanded = { ...DEFAULT_EXPANDED, ...saved };
  const filter: Filter = isFilter(savedFilter) ? savedFilter : "active";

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

  function toggle(classification: Classification) {
    setSaved({ ...saved, [classification]: !expanded[classification] });
  }

  function setParentExpanded(id: number, open: boolean) {
    const others = openParents.filter((openId) => openId !== id);
    setOpenParents(open ? [...others, id] : others);
  }

  // Archiving and restoring can change several categories at once (a parent
  // and all its descendants), so reload the list instead of patching one row.
  async function refreshList() {
    setCategories(await listCategories());
  }

  async function handleCreate(classification: Classification, name: string, parentId?: number) {
    const created = await createCategory({ name, classification, parent_id: parentId });
    setCategories((current) => [...current, created]);
  }

  async function handleRename(id: number, name: string) {
    const updated = await renameCategory(id, name);
    setCategories((current) => current.map((item) => (item.id === id ? updated : item)));
  }

  // "Gym" archived. / "Gym" and 3 subcategories archived.
  function describe(category: Category, verb: string): string {
    const count = categories.filter((item) => item.parent_id === category.id).length;
    if (count === 0) return `“${category.name}” ${verb}.`;
    const noun = count === 1 ? "subcategory" : "subcategories";
    return `“${category.name}” and ${count} ${noun} ${verb}.`;
  }

  async function handleRestore(category: Category) {
    await restoreCategory(category.id);
    await refreshList();
    setNotice({ message: describe(category, "restored") });
  }

  async function handleArchive(category: Category) {
    await archiveCategory(category.id);
    await refreshList();
    setNotice({
      message: describe(category, "archived"),
      undo: () => handleRestore(category),
    });
  }

  async function handleDelete(category: Category) {
    await deleteCategory(category.id);
    setCategories((current) => current.filter((item) => item.id !== category.id));
    setNotice({ message: `“${category.name}” deleted.` });
  }

  async function handleUndo() {
    if (!notice?.undo) return;
    try {
      await notice.undo();
    } catch (requestError) {
      setNotice({ message: errorMessage(requestError, "Could not undo. Please try again.") });
    }
  }

  return (
    <>
      <header className="categories-header">
        <div>
          <h1 className="categories-title">Categories</h1>
          <p className="categories-description">
            Organise your money into Income, Expenses, Debt and Investments.
          </p>
        </div>

        <div className="categories-filter" role="group" aria-label="Show categories">
          {FILTERS.map(({ value, label }) => (
            <button
              key={value}
              className="categories-filter-button"
              type="button"
              aria-pressed={filter === value}
              onClick={() => setFilter(value)}
            >
              {label}
            </button>
          ))}
        </div>
      </header>

      {notice && (
        <div className="categories-notice" role="status">
          <span className="categories-notice-text">{notice.message}</span>
          {notice.undo && (
            <button className="categories-notice-button" type="button" onClick={() => void handleUndo()}>
              Undo
            </button>
          )}
          <button className="categories-notice-button" type="button" onClick={() => setNotice(null)}>
            Dismiss
          </button>
        </div>
      )}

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
        SECTIONS.map(({ classification, label }) => {
          const { rows, count } = buildTree(
            categories.filter((item) => item.classification === classification),
            filter,
          );
          return (
            <CategorySection
              key={classification}
              label={label}
              rows={rows}
              count={count}
              expanded={expanded[classification]}
              canAdd={filter !== "archived"}
              emptyText={filter === "archived" ? "No archived categories here." : "Nothing here yet."}
              isParentExpanded={(id) => openParents.includes(id)}
              onSetParentExpanded={setParentExpanded}
              onToggle={() => toggle(classification)}
              onCreate={(name, parentId) => handleCreate(classification, name, parentId)}
              onRename={handleRename}
              onArchive={handleArchive}
              onRestore={handleRestore}
              onDelete={handleDelete}
            />
          );
        })}
    </>
  );
}