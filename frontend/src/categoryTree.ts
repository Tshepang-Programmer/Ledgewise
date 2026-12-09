import type { Category } from "./api";

export type Filter = "active" | "archived" | "all";

export type TreeRow = { parent: Category; children: Category[] };

export function matchesFilter(category: Category, filter: Filter): boolean {
  return filter === "all" || category.is_archived === (filter === "archived");
}

// Turns one section's flat list into parent rows with their subcategories.
// A subcategory is shown only if it matches the filter. A parent is shown if it
// matches too, or if one of its subcategories does (so the child has a home).
// `count` is the number of categories that actually match the filter.
export function buildTree(items: Category[], filter: Filter): { rows: TreeRow[]; count: number } {
  const childrenByParent = new Map<number, Category[]>();
  for (const item of items) {
    if (item.parent_id === null || !matchesFilter(item, filter)) continue;
    const siblings = childrenByParent.get(item.parent_id) ?? [];
    siblings.push(item);
    childrenByParent.set(item.parent_id, siblings);
  }

  const rows: TreeRow[] = [];
  let count = 0;
  for (const item of items) {
    if (item.parent_id !== null) continue;
    const children = childrenByParent.get(item.id) ?? [];
    const matches = matchesFilter(item, filter);
    if (!matches && children.length === 0) continue;
    rows.push({ parent: item, children });
    count += (matches ? 1 : 0) + children.length;
  }

  return { rows, count };
}