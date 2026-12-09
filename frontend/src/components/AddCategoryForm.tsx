import { useEffect, useRef, useState, type FormEvent } from "react";

import { errorMessage } from "../errors";

type AddCategoryFormProps = {
  ariaLabel: string;
  onSubmit: (name: string) => Promise<void>;
  onCancel: () => void;
};

// The small "type a name, press Add" form, used for categories and subcategories.
export default function AddCategoryForm({ ariaLabel, onSubmit, onCancel }: AddCategoryFormProps) {
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) {
      setError("Enter a name.");
      return;
    }

    setSaving(true);
    setError("");
    try {
      await onSubmit(trimmed);
    } catch (requestError) {
      setError(errorMessage(requestError, "Could not add the category. Please try again."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="cat-add-form" onSubmit={handleSubmit}>
      <input
        ref={inputRef}
        className="cat-input"
        aria-label={ariaLabel}
        placeholder="Category name"
        value={name}
        maxLength={100}
        disabled={saving}
        onChange={(event) => setName(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Escape") onCancel();
        }}
      />
      <button className="cat-button" type="submit" disabled={saving}>
        {saving ? "Adding…" : "Add"}
      </button>
      <button className="cat-button cat-button-quiet" type="button" onClick={onCancel}>
        Cancel
      </button>
      {error && (
        <p className="cat-error" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}