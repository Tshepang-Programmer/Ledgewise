// frontend/src/categoryOptions.ts
import type { Category, Classification } from "./api";

export type CategoryOption = { id: number; label: string };
export type CategoryOptionGroup = { classification: Classification; options: CategoryOption[] };

const SECTION_ORDER: Classification[] = ["income", "expense", "debt", "investment"];

// Categories grouped by section for a <select>, a subcategory shown as
// "Parent › Child" and an archived one marked "(archived)". `isUsable` decides
// which categories are offered: the add form hides archived ones, the filter
// shows them all because old transactions still sit in them.
export function groupCategoryOptions(
  categories: Category[],
  isUsable: (category: Category) => boolean,
): CategoryOptionGroup[] {
  const byId = new Map(categories.map((category) => [category.id, category]));

  return SECTION_ORDER.map((classification) => {
    const options = categories
      .filter((category) => category.classification === classification && isUsable(category))
      .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id)
      .map((category) => {
        const parent = category.parent_id === null ? undefined : byId.get(category.parent_id);
        const base = parent ? `${parent.name} › ${category.name}` : category.name;
        return { id: category.id, label: category.is_archived ? `${base} (archived)` : base };
      });
    return { classification, options };
  }).filter((group) => group.options.length > 0);
}