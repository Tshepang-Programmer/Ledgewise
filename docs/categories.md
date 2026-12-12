# Category management specification (Phase 2)

**Version:** 1.3 (revises v1.1 of 2026-12-04)
**Status:** Approved for planning
**Scope:** Personal category management, built so workspaces can be added later.

Changes from v1.1: ownership is the user (`user_id`), not a workspace (D1 in `DECISIONS.md`); the phase is split into slices 2.0 to 2.4 (see `PLAN.md`); data model, rules and tests are made concrete. Also in v1.3 (2026-12-06): archive and restore cascade to descendants, and deleting a category that has transactions offers a choice instead of keeping a snapshot (D13, D16, D17).

## Objective
A flexible category system with four independent classifications (Income, Expenses, Debt, Investments). Users can create, customise, organise, archive and restore categories, with two levels of nesting (a category and its subcategories).

## Confirmed decisions
- Predefined categories are provided and can be customised.
- Two levels: a top-level category and its subcategories (amended in D11; the original idea was unlimited nesting).
- Names, icons, colours and descriptions are customisable.
- Archive-first deletion lifecycle.
- Deleting a category that has transactions offers a choice: delete those transactions too, or keep them uncategorised (D13).
- Income, Expenses, Debt and Investments appear in separate sections.
- Every category is owned by a user (`user_id`).

## Default categories
Provisioned when a user registers, and by a one-off script for accounts that existed before categories. All are top-level, `is_default = true`, and fully editable.

| Section | Defaults |
|---|---|
| Income | Salary, Freelance income, Rental income, Business income, Dividends, Interest |
| Expenses | Housing, Groceries, Transportation, Healthcare, Education, Entertainment, Insurance, Utilities |
| Debt | Credit cards, Personal loans, Vehicle finance, Home loans, Student loans |
| Investments | Shares, ETFs, Unit trusts, Retirement investments, Property investments, Cryptocurrency, Fixed deposits |

Each default gets a sensible icon key and colour key. Provisioning must be safe to run twice (it skips names that already exist).

Categories describe financial activity but do not decide accounting treatment. Loan principal versus interest and investment contributions versus returns belong to the Payment Planner's design (Phase 4), not to categories.

## Data model: `categories`
| Column | Type | Notes |
|---|---|---|
| `id` | integer PK | |
| `user_id` | FK `users.id`, `ON DELETE CASCADE`, indexed, not null | the owner |
| `parent_id` | FK `categories.id`, nullable | self-reference; used from 2.3 |
| `name` | string(100), not null | |
| `classification` | enum: `income`, `expense`, `debt`, `investment` | stored non-natively; a child always equals its parent's |
| `icon` | string(32), not null | key from the fixed icon set |
| `colour` | string(16), not null | key from the fixed palette |
| `description` | text, nullable | |
| `is_archived` | boolean | server default false |
| `is_default` | boolean | server default false |
| `sort_order` | integer | server default 0; ordering within siblings |
| `created_at`, `updated_at` | timestamptz | server default `now()`; `updated_at` also `onupdate` |

### Uniqueness (case-insensitive)
- Top-level: unique on `(user_id, classification, lower(name))` where `parent_id IS NULL`.
- Subcategories: unique on `(user_id, parent_id, lower(name))` where `parent_id IS NOT NULL`.
- Two partial indexes are needed because Postgres treats NULLs as distinct. Archived categories keep their names reserved, so a restore never collides.
- Give each index an explicit name; the naming convention doesn't cover expression indexes.

## Hierarchy rules (slice 2.3)
- Two levels only; the parent is optional. A subcategory takes its parent's section, and a category with children can't become a child, so cycles can't happen.
- A child's classification equals its parent's. The API sets it from the parent and rejects a mismatch.
- A category can't be its own ancestor (reject cycles when changing a parent).
- Moving a category under a parent of a different classification is rejected, except that a top-level category with children may change classification only if the change is applied to all its descendants (decide the exact rule in 2.3).
- A parent can't be permanently deleted while it has children.
- Optional advanced exercise: enforce classification consistency in the database with a composite foreign key.

## Lifecycle (slice 2.2)
- **Active:** available for new financial records.
- **Archived:** hidden from normal selection; history intact; restorable. Archiving a parent archives all its descendants. Restoring a parent restores all its descendants. A child can't be restored while its parent is archived (D17).
- **Permanently deleted:** only an archived category with no children can be deleted. If transactions use it, the user chooses to delete them too (with a count and typed confirmation) or keep them uncategorised; kept transactions are classified by sign, whatever the section (D13, D16, D31). The choice dialog and `?transactions=keep|delete` arrived in slice 3.5.

## API (all routes scoped to the logged-in user; another user's ID returns 404)
| Slice | Method and path | Result |
|---|---|---|
| 2.1 | `POST /categories` | 201 with the new category; 409 on a duplicate name |
| 2.1 | `GET /categories` | 200, the user's categories (filters added later: archived, classification, search) |
| 2.1 | `PATCH /categories/{id}` | 200 with the updated category (name in 2.1; icon, colour, description and parent in 2.4) |
| 2.2 | `POST /categories/{id}/archive`, `POST /categories/{id}/restore` | 200 with the category; both cascade to subcategories (D17) |
| 2.2 | `DELETE /categories/{id}` | 204; 409 unless the category is archived and has no subcategories |
| 3.5 | `GET /categories/{id}/impact` | 200 with `{ "transaction_count": N }` |
| 3.5 | `DELETE /categories/{id}?transactions=keep\|delete` | needed when the category has transactions; without it, 409 and nothing changes (D31) |
| 2.3 | `PATCH` accepts `parent_id` | 200, or 400/409 on a cycle or mismatch |
| 2.4 | `PUT /categories/order` | the complete sibling group in the new order; search is client-side (D27, D28) |

Provisioning of defaults happens inside the registration transaction, so a new user never exists without categories.

## Interface
Four separate sections following `docs/DESIGN.md`: a clean default view, with the extra controls revealed on hover, focus or request. Mockups: https://claude.ai/artifact/XfVp7B9SX2P7Yv5nfBfM99. Both themes are required.

## Tests required
- **Isolation:** user A cannot list, read, rename, archive, restore or delete user B's categories (404 each).
- **Uniqueness:** case-insensitive duplicates rejected at top level and under a parent; the same name is fine for different users, classifications and parents.
- **Defaults:** a new user gets the full default set; running the provisioning twice adds nothing.
- **Validation:** unknown icon or colour key, empty or oversized name, invalid classification.
- **Hierarchy:** cycles, classification mismatch, deleting a parent with children.
- **Lifecycle:** archived hidden by default; archiving a parent archives all descendants; restoring a parent restores them; restoring a child under an archived parent is refused; delete rules hold.
- **Auth:** every endpoint rejects missing and invalid tokens.

## Excluded from Phase 2
Transaction recording, loan management, investment portfolios and performance, budgets and savings goals, dashboards and analytics, enterprise department-level categories.

## Definition of done
All four classifications work; defaults are provisioned (and the existing account backfilled); customisation and nesting work; archive, restore and delete rules work; the delete-with-transactions choice is implemented (slice 3.5); cross-user isolation is tested; the interface supports both themes; tests pass and these docs are current.
