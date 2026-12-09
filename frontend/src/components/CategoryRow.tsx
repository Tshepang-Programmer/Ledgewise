import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import type { Category } from "../api";
import { errorMessage } from "../errors";
import CategoryIcon from "./CategoryIcon";
import Icon from "./Icon";

type CategoryRowProps = {
  category: Category;
  isChild?: boolean;
  childCount?: number;
  childrenOpen?: boolean;
  onToggleChildren?: () => void;
  onAddChild?: () => void;
  onRename: (id: number, name: string) => Promise<void>;
  onArchive: (category: Category) => Promise<void>;
  onRestore: (category: Category) => Promise<void>;
  onDelete: (category: Category) => Promise<void>;
};

type Mode = "view" | "edit" | "confirm-delete";

export default function CategoryRow({
  category,
  isChild = false,
  childCount = 0,
  childrenOpen = false,
  onToggleChildren,
  onAddChild,
  onRename,
  onArchive,
  onRestore,
  onDelete,
}: CategoryRowProps) {
  const [mode, setMode] = useState<Mode>("view");
  const [draft, setDraft] = useState(category.name);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (mode === "edit") inputRef.current?.select();
  }, [mode]);

  // Runs one action, shows the API's message if it fails, and reports success.
  async function run(action: () => Promise<void>, fallback: string): Promise<boolean> {
    setBusy(true);
    setError("");
    try {
      await action();
      return true;
    } catch (requestError) {
      setError(errorMessage(requestError, fallback));
      return false;
    } finally {
      setBusy(false);
    }
  }

  function startEditing() {
    setDraft(category.name);
    setError("");
    setMode("edit");
  }

  function backToView() {
    setMode("view");
    setError("");
  }

  async function handleRename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = draft.trim();

    if (!name) {
      setError("Enter a name.");
      return;
    }
    if (name === category.name) {
      backToView();
      return;
    }

    const saved = await run(() => onRename(category.id, name), "Could not save. Please try again.");
    if (saved) setMode("view");
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Escape") backToView();
  }

  return (
    <div className="cat-row" data-archived={category.is_archived}>
      {!isChild &&
        (childCount > 0 ? (
          <button
            className="cat-row-toggle"
            type="button"
            aria-expanded={childrenOpen}
            aria-label={`${childrenOpen ? "Hide" : "Show"} subcategories of ${category.name}`}
            onClick={onToggleChildren}
          >
            <span className="cat-chevron" data-collapsed={!childrenOpen}>
              <Icon name="chevronUp" />
            </span>
          </button>
        ) : (
          <span className="cat-row-toggle-spacer" aria-hidden="true" />
        ))}
      <CategoryIcon icon={category.icon} colour={category.colour} size={isChild ? 30 : 36} />

      {mode === "edit" && (
        <form className="cat-edit" onSubmit={handleRename}>
          <input
            ref={inputRef}
            className="cat-input"
            aria-label={`New name for ${category.name}`}
            value={draft}
            maxLength={100}
            disabled={busy}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={handleKeyDown}
          />
          <button className="cat-button" type="submit" disabled={busy}>
            {busy ? "Saving…" : "Save"}
          </button>
          <button className="cat-button cat-button-quiet" type="button" onClick={backToView}>
            Cancel
          </button>
        </form>
      )}

      {mode === "confirm-delete" && (
        <div className="cat-confirm">
          <p className="cat-confirm-text">
            Delete “{category.name}” permanently? This can’t be undone.
          </p>
          <button
            className="cat-button cat-button-danger"
            type="button"
            disabled={busy}
            onClick={() => void run(() => onDelete(category), "Could not delete. Please try again.")}
          >
            {busy ? "Deleting…" : "Delete"}
          </button>
          <button className="cat-button cat-button-quiet" type="button" onClick={backToView}>
            Cancel
          </button>
        </div>
      )}

      {mode === "view" && (
        <>
          <span className="cat-name">{category.name}</span>
          {category.is_archived && <span className="cat-badge">Archived</span>}
          {childCount > 0 && (
            <span className="cat-subcount">
              {childCount} {childCount === 1 ? "subcategory" : "subcategories"}
            </span>
          )}
          <span className="cat-actions">
            {category.is_archived ? (
              <>
                <button
                  className="cat-action"
                  type="button"
                  disabled={busy}
                  aria-label={`Restore ${category.name}`}
                  onClick={() => void run(() => onRestore(category), "Could not restore. Please try again.")}
                >
                  Restore
                </button>
                <button
                  className="cat-action cat-action-danger"
                  type="button"
                  aria-label={`Delete ${category.name}`}
                  onClick={() => {
                    setError("");
                    setMode("confirm-delete");
                  }}
                >
                  Delete
                </button>
              </>
            ) : (
              <>
                <button
                  className="cat-action"
                  type="button"
                  aria-label={`Rename ${category.name}`}
                  onClick={startEditing}
                >
                  Rename
                </button>
                {onAddChild && !isChild && (
                  <button
                    className="cat-action"
                    type="button"
                    aria-label={`Add a subcategory to ${category.name}`}
                    onClick={onAddChild}
                  >
                    + Subcategory
                  </button>
                )}
                <button
                  className="cat-action"
                  type="button"
                  disabled={busy}
                  aria-label={`Archive ${category.name}`}
                  onClick={() => void run(() => onArchive(category), "Could not archive. Please try again.")}
                >
                  Archive
                </button>
              </>
            )}
          </span>
        </>
      )}

      {error && (
        <p className="cat-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}