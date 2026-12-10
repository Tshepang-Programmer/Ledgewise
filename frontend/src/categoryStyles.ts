import type { Classification } from "./api";

// The icon and colour keys the API accepts, with a readable label for each.
// The drawing of each icon lives in CategoryIcon; the colours live in CategoryIcon.css.
export const ICON_OPTIONS = [
  { key: "cart", label: "Shopping cart" },
  { key: "home", label: "Home" },
  { key: "car", label: "Car" },
  { key: "heart", label: "Heart" },
  { key: "book", label: "Book" },
  { key: "film", label: "Film" },
  { key: "shield", label: "Shield" },
  { key: "lightning", label: "Lightning" },
  { key: "briefcase", label: "Briefcase" },
  { key: "credit-card", label: "Credit card" },
  { key: "dollar", label: "Dollar" },
  { key: "tag", label: "Tag" },
] as const;

export const COLOUR_OPTIONS = [
  { key: "emerald", label: "Emerald" },
  { key: "blue", label: "Blue" },
  { key: "violet", label: "Violet" },
  { key: "amber", label: "Amber" },
  { key: "rose", label: "Rose" },
  { key: "teal", label: "Teal" },
  { key: "orange", label: "Orange" },
  { key: "sky", label: "Sky" },
  { key: "indigo", label: "Indigo" },
] as const;

export const CLASSIFICATION_LABELS: Record<Classification, string> = {
  income: "Income",
  expense: "Expenses",
  debt: "Debt",
  investment: "Investments",
};
