import { useEffect, useId, useRef, useState, type FormEvent, type MouseEvent } from "react";

import type { Category, CategoryChanges } from "../api";
import { CLASSIFICATION_LABELS, COLOUR_OPTIONS, ICON_OPTIONS } from "../categoryStyles";
import { errorMessage } from "../errors";
import CategoryIcon from "./CategoryIcon";
import Icon from "./Icon";
import "./EditCategoryDialog.css";

type EditCategoryDialogProps = {
  category: Category;
  categories: Category[];
  onClose: () => void;
  onSave: (id: number, changes: CategoryChanges) => Promise<void>;
  onArchive: (category: Category) => Promise<void>;
};

export default function EditCategoryDialog({
  category,
  categories,
  onClose,
  onSave,
  onArchive,
}: EditCategoryDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const nameId = useId();
  const parentId = useId();
  const descriptionId = useId();

  const [name, setName] = useState(category.name);
  const [parent, setParent] = useState<number | null>(category.parent_id);
  const [icon, setIcon] = useState(category.icon);
  const [colour, setColour] = useState(category.colour);
  const [description, setDescription] = useState(category.description ?? "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // The browser's own modal: it traps focus, closes on Escape and dims the page.
  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  const hasChildren = categories.some((item) => item.parent_id === category.id);
  // A category can sit under a top-level category of the same section, never
  // under itself. An active category can't move under an archived parent.
  const parentOptions = categories.filter(
    (item) =>
      item.parent_id === null &&
      item.id !== category.id &&
      item.classification === category.classification &&
      (category.is_archived || !item.is_archived),
  );

  function close() {
    dialogRef.current?.close();
  }

  function handleBackdropClick(event: MouseEvent<HTMLDialogElement>) {
    // Clicks on the dimmed backdrop land on the <dialog> element itself.
    if (event.target === event.currentTarget) close();
  }

  async function run(action: () => Promise<void>, fallback: string) {
    setBusy(true);
    setError("");
    try {
      await action();
      close();
    } catch (requestError) {
      setError(errorMessage(requestError, fallback));
      setBusy(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedName = name.trim();
    if (!trimmedName) {
      setError("Enter a name.");
      return;
    }

    // Send only what actually changed.
    const changes: CategoryChanges = {};
    if (trimmedName !== category.name) changes.name = trimmedName;
    if (icon !== category.icon) changes.icon = icon;
    if (colour !== category.colour) changes.colour = colour;
    const newDescription = description.trim() || null;
    if (newDescription !== (category.description ?? null)) changes.description = newDescription;
    if (parent !== category.parent_id) changes.parent_id = parent;

    if (Object.keys(changes).length === 0) {
      close();
      return;
    }
    await run(() => onSave(category.id, changes), "Could not save. Please try again.");
  }

  return (
    <dialog
      ref={dialogRef}
      className="cat-dialog"
      aria-labelledby={`${nameId}-title`}
      onClose={onClose}
      onClick={handleBackdropClick}
    >
      <form className="cat-dialog-body" onSubmit={handleSubmit}>
        <div className="cat-dialog-header">
          <div>
            <h2 className="cat-dialog-title" id={`${nameId}-title`}>
              Edit category
            </h2>
            <p className="cat-dialog-subtitle">
              {category.name} · {CLASSIFICATION_LABELS[category.classification]}
            </p>
          </div>
          <button className="cat-dialog-close" type="button" aria-label="Close" onClick={close}>
            <Icon name="close" />
          </button>
        </div>

        <div className="cat-field">
          <label className="cat-field-label" htmlFor={nameId}>
            Name
          </label>
          <input
            id={nameId}
            className="cat-input"
            value={name}
            maxLength={100}
            disabled={busy}
            onChange={(event) => setName(event.target.value)}
          />
        </div>

        <div className="cat-field-row">
          <div className="cat-field">
            <label className="cat-field-label" htmlFor={parentId}>
              Parent category
            </label>
            <select
              id={parentId}
              className="cat-input"
              value={parent ?? ""}
              disabled={busy || hasChildren}
              onChange={(event) =>
                setParent(event.target.value === "" ? null : Number(event.target.value))
              }
            >
              <option value="">None (top level)</option>
              {parentOptions.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.name}
                </option>
              ))}
            </select>
          </div>
          <div className="cat-field">
            <span className="cat-field-label">Section</span>
            <span className="cat-readonly">{CLASSIFICATION_LABELS[category.classification]}</span>
          </div>
        </div>
        <p className="cat-hint">
          {hasChildren
            ? "A category with subcategories stays at the top level."
            : "A subcategory always stays in its parent’s section."}
        </p>

        <div className="cat-field">
          <span className="cat-field-label">Icon</span>
          <div className="cat-pick-grid">
            {ICON_OPTIONS.map((option) => {
              const selected = option.key === icon;
              return (
                <button
                  key={option.key}
                  className="cat-pick"
                  type="button"
                  aria-pressed={selected}
                  aria-label={option.label}
                  disabled={busy}
                  onClick={() => setIcon(option.key)}
                >
                  <CategoryIcon icon={option.key} colour={selected ? colour : "none"} size={36} />
                </button>
              );
            })}
          </div>
        </div>

        <div className="cat-field">
          <span className="cat-field-label">Colour</span>
          <div className="cat-swatch-row">
            {COLOUR_OPTIONS.map((option) => {
              const selected = option.key === colour;
              return (
                <button
                  key={option.key}
                  className="cat-swatch-button"
                  type="button"
                  aria-pressed={selected}
                  aria-label={option.label}
                  disabled={busy}
                  onClick={() => setColour(option.key)}
                >
                  <CategoryIcon icon="tag" colour={option.key} size={30} />
                </button>
              );
            })}
          </div>
        </div>

        <div className="cat-field">
          <label className="cat-field-label" htmlFor={descriptionId}>
            Description <span className="cat-field-optional">(optional)</span>
          </label>
          <textarea
            id={descriptionId}
            className="cat-input cat-textarea"
            rows={3}
            maxLength={500}
            value={description}
            disabled={busy}
            onChange={(event) => setDescription(event.target.value)}
          />
        </div>

        {error && (
          <p className="cat-error" role="alert">
            {error}
          </p>
        )}

        <div className="cat-dialog-footer">
          {!category.is_archived && (
            <button
              className="cat-dialog-archive"
              type="button"
              disabled={busy}
              onClick={() => void run(() => onArchive(category), "Could not archive. Please try again.")}
            >
              Archive
            </button>
          )}
          <button className="cat-button cat-button-quiet cat-dialog-cancel" type="button" onClick={close}>
            Cancel
          </button>
          <button className="cat-button" type="submit" disabled={busy}>
            {busy ? "Saving…" : "Save changes"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
