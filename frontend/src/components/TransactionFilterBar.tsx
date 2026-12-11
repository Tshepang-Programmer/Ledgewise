// frontend/src/components/TransactionFilterBar.tsx
import { useState } from "react";

import type { Category } from "../api";
import { groupCategoryOptions } from "../categoryOptions";
import { CLASSIFICATION_LABELS } from "../categoryStyles";
import "./Transactions.css";

export type FilterValues = {
  from: string;
  to: string;
  category: string; // "" = any, "none" = uncategorised, otherwise a category id
  direction: string; // "" = any, "in" or "out"
};

type TransactionFilterBarProps = {
  searchText: string;
  values: FilterValues;
  categories: Category[];
  onSearchText: (text: string) => void;
  onChange: (name: keyof FilterValues, value: string) => void;
  onClear: () => void;
};

export default function TransactionFilterBar({
  searchText,
  values,
  categories,
  onSearchText,
  onChange,
  onClear,
}: TransactionFilterBarProps) {
  // Search is always visible; the rest sits behind a button (progressive
  // disclosure). It opens by itself when one of those filters is already set.
  const activeCount = Object.values(values).filter((value) => value !== "").length;
  const [open, setOpen] = useState(activeCount > 0);
  const showMore = open || activeCount > 0;
  const hasAny = activeCount > 0 || searchText.trim() !== "";

  // Archived categories are included: old transactions still sit in them.
  const groups = groupCategoryOptions(categories, () => true);

  return (
    <div className="tx-filters">
      <div className="tx-filters-top">
        <input
          className="tx-input tx-search"
          type="search"
          aria-label="Search transactions"
          placeholder="Search descriptions"
          value={searchText}
          onChange={(event) => onSearchText(event.target.value)}
        />
        <button
          className="tx-button tx-button-quiet"
          type="button"
          aria-expanded={showMore}
          onClick={() => setOpen(!showMore)}
        >
          Filters{activeCount > 0 ? ` (${activeCount})` : ""}
        </button>
        {hasAny && (
          <button className="tx-action" type="button" onClick={onClear}>
            Clear filters
          </button>
        )}
      </div>

      {showMore && (
        <div className="tx-filters-more">
          <label className="tx-filter">
            <span className="tx-filter-label">From</span>
            <input
              className="tx-input"
              type="date"
              value={values.from}
              max={values.to || undefined}
              onChange={(event) => onChange("from", event.target.value)}
            />
          </label>
          <label className="tx-filter">
            <span className="tx-filter-label">To</span>
            <input
              className="tx-input"
              type="date"
              value={values.to}
              min={values.from || undefined}
              onChange={(event) => onChange("to", event.target.value)}
            />
          </label>
          <label className="tx-filter">
            <span className="tx-filter-label">Category</span>
            <select
              className="tx-input"
              value={values.category}
              onChange={(event) => onChange("category", event.target.value)}
            >
              <option value="">Any category</option>
              <option value="none">Uncategorised</option>
              {groups.map((group) => (
                <optgroup key={group.classification} label={CLASSIFICATION_LABELS[group.classification]}>
                  {group.options.map((option) => (
                    <option key={option.id} value={String(option.id)}>
                      {option.label}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </label>
          <label className="tx-filter">
            <span className="tx-filter-label">Type</span>
            <select
              className="tx-input"
              value={values.direction}
              onChange={(event) => onChange("direction", event.target.value)}
            >
              <option value="">Money in and out</option>
              <option value="in">Money in</option>
              <option value="out">Money out</option>
            </select>
          </label>
        </div>
      )}
    </div>
  );
}