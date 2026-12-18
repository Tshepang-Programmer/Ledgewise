<!-- docs/specs/budgets.md -->
# Budgets (Phase 5, slice 5.1)

## What a budget is
A monthly spending limit on one category. A user has at most one budget per category (D44). Only Expenses, Debt and Investments categories can have one; Income cannot.

## What the API shows for a month
For `GET /budgets?month=YYYY-MM` (default: the current month, Africa/Johannesburg):

| Field | Meaning |
|---|---|
| `amount_cents` | The limit. |
| `spent_cents` | Net money out this month in the category and its subcategories, never below zero (refunds reduce it). D43. |
| `planned_cents` | Bills, loan instalments and contributions due this month that are neither paid nor skipped, for the category and its subcategories. D45. |
| `overdue_cents` | The part of `planned_cents` whose due date is before today. |
| `remaining_cents` | `amount_cents - spent_cents - planned_cents`. Negative means over. |
| `spent_percent`, `committed_percent` | Spent, and spent plus planned, as whole percents of the limit. Can exceed 100. |
| `status` | `over` if spent plus planned is above the limit; `near` at 80% or more; otherwise `ok`. |

Paid plans are already inside `spent_cents`, because paying creates a transaction (D15). Planned never counts a paid or skipped due date, so nothing is counted twice.

## Totals
`totals` adds up the budgets, except that a subcategory budget whose parent also has a budget is left out, because the parent's spent already includes it.

## Rules
- Creating needs an active, own category from Expenses, Debt or Investments (404, 409, 422).
- A second budget on the same category is a 409.
- Only the limit can be changed. To budget a different category, delete and create.
- Archiving a category keeps its budget; the row is flagged `category_archived`. Deleting a category deletes its budget.
- Another user's budget or category is a 404 (D7).

## Not in 5.1
Rollover, weekly and yearly periods, per-month overrides, income targets.