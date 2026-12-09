import { useEffect, useId, useRef, useState, type FormEvent } from "react";

import { ApiError, type Category } from "../api";
import CategoryRow from "./CategoryRow";
import Icon from "./Icon";
import "./CategorySection.css";

type CategorySectionProps = {
  label: string;
  categories: Category[];
  expanded: boolean;
  onToggle: () => void;
  onCreate: (name: string) => Promise<void>;
  onRename: (id: number, name: string) => Promise<void>;
};

export default function CategorySection({
  label,
  categories,
  expanded,
  onToggle,
  onCreate,
  onRename,
}: CategorySectionProps) {
  const headingId = useId();
  const panelId = useId();

  const [adding, setAdding] = useState(false);
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (adding) inputRef.current?.focus();
  }, [adding]);

  function closeForm() {
    setAdding(false);
    setName("");
    setError("");
  }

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
      await onCreate(trimmed);
      closeForm();
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : "Could not add the category. Please try again.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="cat-section" aria-labelledby={headingId}>
      <h2 className="cat-section-heading" id={headingId}>
        <button
          className="cat-section-toggle"
          type="button"
          aria-expanded={expanded}
          aria-controls={panelId}
          onClick={onToggle}
        >
          <span className="cat-chevron" data-collapsed={!expanded}>
            <Icon name="chevronUp" />
          </span>
          <span>{label}</span>
          <span className="cat-section-count">{categories.length}</span>
        </button>
      </h2>

      <div className="cat-section-body" id={panelId} hidden={!expanded}>
        {categories.length === 0 ? (
          <p className="cat-empty">No {label.toLowerCase()} categories yet.</p>
        ) : (
          <ul className="cat-list">
            {categories.map((category) => (
              <CategoryRow key={category.id} category={category} onRename={onRename} />
            ))}
          </ul>
        )}

        {adding ? (
          <form className="cat-add-form" onSubmit={handleSubmit}>
            <input
              ref={inputRef}
              className="cat-input"
              aria-label={`Name for the new ${label.toLowerCase()} category`}
              placeholder="Category name"
              value={name}
              maxLength={100}
              disabled={saving}
              onChange={(event) => setName(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Escape") closeForm();
              }}
            />
            <button className="cat-button" type="submit" disabled={saving}>
              {saving ? "Adding…" : "Add"}
            </button>
            <button className="cat-button cat-button-quiet" type="button" onClick={closeForm}>
              Cancel
            </button>
            {error && (
              <p className="cat-error" role="alert">
                {error}
              </p>
            )}
          </form>
        ) : (
          <button className="cat-add-button" type="button" onClick={() => setAdding(true)}>
            + Add category
          </button>
        )}
      </div>
    </section>
  );
}