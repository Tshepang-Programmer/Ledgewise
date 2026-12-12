# Transactions (Phase 3): reference

**Status:** built and working (slices 3.1 to 3.5, finished 2026-12-12).
**Scope:** personal transactions, ZAR only, owned by a user (`user_id`, D1). Decisions: D8, D15, D29, D30, D31 in `DECISIONS.md`.

## Data model: `transactions`
| Column | Type | Notes |
|---|---|---|
| `id` | integer, primary key | |
| `user_id` | foreign key to `users`, `ON DELETE CASCADE` | every query is filtered by it |
| `category_id` | foreign key to `categories`, nullable, `ON DELETE SET NULL` | null means Uncategorised |
| `amount_cents` | bigint | signed: negative is money out, positive is money in. A CHECK (`amount_not_zero`) rejects zero |
| `occurred_on` | date | the day it happened, not when it was entered |
| `description` | varchar(255) | trimmed, required |
| `created_at`, `updated_at` | timestamptz | |

Index: `(user_id, occurred_on)` for the list. Amounts are limited to ±R1 000 000 000 by the API.

## API (all routes scoped to the logged-in user; another user's ID returns 404)
| Method and path | Result |
|---|---|
| `POST /transactions` | 201. 404 if the category is unknown or not yours; 409 if it is archived; 422 on a zero or fractional amount, a blank description or a bad date |
| `GET /transactions` | 200 `{ items, total }`, newest first. Query parameters below |
| `GET /transactions/{id}` | 200, or 404 |
| `PATCH /transactions/{id}` | 200. Partial update: an unsent field is unchanged, `category_id: null` makes it uncategorised, an empty body or a null amount, date or description is 422. The category is only re-checked when it actually changes, so a transaction in an archived category can still be edited |
| `DELETE /transactions/{id}` | 204, or 404 |

### `GET /transactions` parameters (all optional)
| Parameter | Meaning |
|---|---|
| `from`, `to` | inclusive date range; `from` after `to` is 422 |
| `category_id` | that category **and its subcategories**; 404 if unknown or not yours; archived categories can be filtered |
| `uncategorised=true` | only transactions without a category; can't be combined with `category_id` (422) |
| `direction` | `in` (positive) or `out` (negative) |
| `q` | text in the description; case-insensitive; blank is ignored; at most 100 characters; `%`, `_` and `\` match themselves |
| `limit`, `offset` | `limit` 1 to 200 (default 50), `offset` 0 or more |

`total` is the number of matches, not the size of the page. Filters combine with AND. The order is `occurred_on` descending, then `id` descending, so paging is stable.

## Interface
- **Transactions page:** day groups ("Today", "Yesterday", then dates), a category icon (a tag if uncategorised), description and category name, and the amount on the right: green with + for money in, red with − for money out (the sign is there too, so colour is never the only cue). Edit and Delete show on hover or focus, and always on touch screens; Delete asks in the row.
- **Add and edit dialog:** Money out / Money in toggle, a positive amount in rand, a date (today by default), a description and an optional category grouped by section. A transaction already in an archived category keeps it as an option, marked "(archived)".
- **Filter bar:** search is always visible; date range, category and type open behind a Filters button, which opens by itself when one is set. Filters live in the URL. "Showing 50 of 312" and a Load more button handle long lists.
- **Delete-category dialog (Categories page):** shows how many transactions are affected, preselects Keep them (uncategorised), and requires typing `DELETE` before it will delete them too.

## Tests (backend, `tests/`)
`test_transactions.py` (create, list, read, validation, isolation), `test_transaction_changes.py` (edit and delete), `test_transaction_filters.py` (every filter, combinations, paging, escaping, isolation) and `test_category_delete_transactions.py` (impact, the keep and delete choices, and what must not be touched). 209 backend tests pass in total.

## Excluded from Phase 3
Transfers between accounts, multiple accounts, attachments and receipts, recurring transactions (the Payment Planner, Phase 4), CSV import and export (Phase 6), totals and charts (Phase 6), bulk edit, and a "reconciled" flag.
