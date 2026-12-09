import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { ApiError, type Category } from "../api";
import CategoryIcon from "./CategoryIcon";

type CategoryRowProps = {
  category: Category;
  onRename: (id: number, name: string) => Promise<void>;
};

export default function CategoryRow({ category, onRename }: CategoryRowProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(category.name);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (editing) inputRef.current?.select();
  }, [editing]);

  function startEditing() {
    setDraft(category.name);
    setError("");
    setEditing(true);
  }

  function cancel() {
    setEditing(false);
    setError("");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = draft.trim();

    if (!name) {
      setError("Enter a name.");
      return;
    }
    if (name === category.name) {
      cancel();
      return;
    }

    setSaving(true);
    setError("");
    try {
      await onRename(category.id, name);
      setEditing(false);
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : "Could not save. Please try again.",
      );
    } finally {
      setSaving(false);
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Escape") cancel();
  }

  return (
    <li className="cat-row">
      <CategoryIcon icon={category.icon} colour={category.colour} />

      {editing ? (
        <form className="cat-edit" onSubmit={handleSubmit}>
          <input
            ref={inputRef}
            className="cat-input"
            aria-label={`New name for ${category.name}`}
            value={draft}
            maxLength={100}
            disabled={saving}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={handleKeyDown}
          />
          <button className="cat-button" type="submit" disabled={saving}>
            {saving ? "Saving…" : "Save"}
          </button>
          <button className="cat-button cat-button-quiet" type="button" onClick={cancel}>
            Cancel
          </button>
          {error && (
            <p className="cat-error" role="alert">
              {error}
            </p>
          )}
        </form>
      ) : (
        <>
          <span className="cat-name">{category.name}</span>
          <button
            className="cat-action"
            type="button"
            aria-label={`Rename ${category.name}`}
            onClick={startEditing}
          >
            Rename
          </button>
        </>
      )}
    </li>
  );
}