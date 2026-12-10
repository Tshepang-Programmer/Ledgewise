import type { Category } from "./api";

export type Filter = "active" | "archived" | "all";

export type TreeRow = { parent: Category; children: Category[] };

function matchesFilter(category: Category, filter: Filter): boolean {
  return filter === "all" || category.is_archived === (filter === "archived");
}

// `search` is already trimmed and lower-case. An empty search matches everything.
function matchesSearch(category: Category, search: string): boolean {
  if (!search) return true;
  return (
    category.name.toLowerCase().includes(search) ||
    (category.description ?? "").toLowerCase().includes(search)
  );
}

// Turns one section's flat list into parent rows with their subcategories.
// A category "matches" when it passes both the filter and the search. A
// subcategory is shown only if it matches. A parent is shown if it matches too,
// or if one of its subcategories does (so the child has a home).
// `count` is the number of categories that actually match.
export function buildTree(
  items: Category[],
  filter: Filter,
  search = "",
): { rows: TreeRow[]; count: number } {
  const matches = (category: Category) =>
    matchesFilter(category, filter) && matchesSearch(category, search);

  const childrenByParent = new Map<number, Category[]>();
  for (const item of items) {
    if (item.parent_id === null || !matches(item)) continue;
    const siblings = childrenByParent.get(item.parent_id) ?? [];
    siblings.push(item);
    childrenByParent.set(item.parent_id, siblings);
  }

  const rows: TreeRow[] = [];
  let count = 0;
  for (const item of items) {
    if (item.parent_id !== null) continue;
    const children = childrenByParent.get(item.id) ?? [];
    const parentMatches = matches(item);
    if (!parentMatches && children.length === 0) continue;
    rows.push({ parent: item, children });
    count += (parentMatches ? 1 : 0) + children.length;
  }

  return { rows, count };
}
