import { useState, type DragEvent } from "react";

import type { Category } from "../api";
import { errorMessage } from "../errors";
import CategoryIcon from "./CategoryIcon";
import Icon from "./Icon";

// Everything a row needs to take part in drag-and-drop. The section owns the
// drag state; the row just reports events and shows the result.
export type RowDnd = {
  isDragging: boolean;
  dropPosition: "before" | "after" | null;
  onDragStart: (event: DragEvent<HTMLElement>, row: HTMLElement | null) => void;
  onDragEnd: () => void;
  onDragOver: (event: DragEvent<HTMLElement>) => void;
  onDrop: (event: DragEvent<HTMLElement>) => void;
};

type CategoryRowProps = {
  category: Category;
  isChild?: boolean;
  childCount?: number;
  childrenOpen?: boolean;
  onToggleChildren?: () => void;
  onAddChild?: () => void;
  dnd?: RowDnd;
  onEdit: (category: Category) => void;
  onArchive: (category: Category) => Promise<void>;
  onRestore: (category: Category) => Promise<void>;
  onDelete: (category: Category) => Promise<void>;
};

type Mode = "view" | "confirm-delete";

export default function CategoryRow({
  category,
  isChild = false,
  childCount = 0,
  childrenOpen = false,
  onToggleChildren,
  onAddChild,
  dnd,
  onEdit,
  onArchive,
  onRestore,
  onDelete,
}: CategoryRowProps) {
  const [mode, setMode] = useState<Mode>("view");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [rowElement, setRowElement] = useState<HTMLDivElement | null>(null);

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

  function backToView() {
    setMode("view");
    setError("");
  }

  return (
    <div
      ref={setRowElement}
      className="cat-row"
      data-archived={category.is_archived}
      data-dragging={dnd?.isDragging || undefined}
      data-drop={dnd?.dropPosition ?? undefined}
      onDragOver={dnd?.onDragOver}
      onDrop={dnd?.onDrop}
    >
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
      {dnd && mode === "view" && (
        <span
          className="cat-handle"
          draggable
          role="img"
          aria-label={`Drag to reorder ${category.name}`}
          title="Drag to reorder"
          onDragStart={(event) => dnd.onDragStart(event, rowElement)}
          onDragEnd={dnd.onDragEnd}
        >
          <svg width="14" height="18" viewBox="0 0 14 18" fill="currentColor" aria-hidden="true">
            <circle cx="4" cy="3" r="1.5" /><circle cx="10" cy="3" r="1.5" />
            <circle cx="4" cy="9" r="1.5" /><circle cx="10" cy="9" r="1.5" />
            <circle cx="4" cy="15" r="1.5" /><circle cx="10" cy="15" r="1.5" />
          </svg>
        </span>
      )}
      <CategoryIcon icon={category.icon} colour={category.colour} size={isChild ? 30 : 36} />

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
                  aria-label={`Edit ${category.name}`}
                  onClick={() => onEdit(category)}
                >
                  Edit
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