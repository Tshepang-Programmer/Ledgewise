<!-- docs/phase-5-0-docs-to-apply.md : NOT a repo doc itself. Copy each block into the file named above it. -->

## 1. Replace the Phase 4 row and add Phase 5 in docs/PLAN.md

In the roadmap table, set Phase 4 to **Done** and Phase 5 to **In progress**.

Add this section after the Phase 4 section:

```markdown
## Phase 5: Budgets and savings goals (spec in `docs/specs/budgets.md`, to be written in 5.1a)

| Slice | Delivers | Done when |
|---|---|---|
| **5.0 Housekeeping and Phase 4 docs** | Feature branches merged into `main`, Phase 4 docs applied, `echo=False`, mypy installed | `main` has all of Phase 4, tests pass there, docs match the code |
| **5.1a Budgets backend** | `budgets` model and migration, month service (limit, spent, planned, remaining, percent), CRUD, tests first | `GET /budgets?month=2026-12` returns correct figures; tests pass |
| **5.1b Budgets screen** | Month picker, spent and planned progress bar, set/edit/remove limit, click-through to filtered Transactions | The bar moves when a transaction is added or a bill is paid, in all three themes |
| **5.2a Savings goals backend** | `savings_goals`, `savings_contributions`, progress computed on read, tests first | Cross-user tests pass; a contribution never creates a transaction |
| **5.2b Savings goals screen** | Goal cards, contribute dialog, history, archive | Add, contribute and archive work in the browser |
| **5.3 Wrap-up** | Budget summary line, "needed per month" on goals, docs, `docs/phases/PHASE-5.md` | Docs and code match |
```

Carry the Phase 4 "Not built" list into the backlog (see the Phase 4 docs). Dashboard stays in Phase 6 (D47).

## 2. Append to docs/DECISIONS.md

### D42. Budgets are monthly, with no rollover
`budgets.period` exists (only `monthly` for now) so weekly or yearly can be added later. Unused budget does not carry into the next month. Rollover can be layered on later without changing stored data.

### D43. Spent is computed, never stored
Spent for a category and month is the sum of that month's transactions for the category and its subcategories (the same lookup the transaction filters use), computed in SQL. It is net: a refund reduces it. Month boundaries are in Africa/Johannesburg time. Trade-off: every read aggregates; in return nothing can drift out of step with the transactions.

### D44. One standing limit per category; parent and child limits are independent
A partial unique index allows one live budget per user and category. A parent's spent includes its children, and child limits are not forced to add up to the parent's. Only Expenses, Debt and Investments categories can have a budget (planned payments land in the last two). Income gets no budget for now.

### D45. Planned is separate from spent
Planned is the sum of unpaid, unskipped due dates in the month for plans in the budget's category, read from the existing Timeline (D34). Remaining = limit - spent - planned. In a past month, planned items are overdue and the screen says so. Paid plans already count in spent because paying creates a transaction (D15).

### D46. Savings contributions are not transactions
`savings_contributions` is its own table. Moving your own money into savings is not spending, so it never touches budgets or expense totals. A negative contribution is a withdrawal. Trade-off: two places record money movement; a link to transactions can be added in Phase 6 if wanted.

### D47. The dashboard stays in Phase 6
It is better built once analytics exist. A small version can be pulled into 5.3 if wanted.

## 3. Run in PowerShell (slice 5.0)

Check which branches exist first, since I have not seen their exact names:

```powershell
git fetch --all --prune
git branch -a
git status        # must be clean before you start
```

Merge each branch through a pull request, in this order, waiting for the tests to pass on `main` after each one (replace the names with yours):

```powershell
# 1 category-customisation, 2 transactions, 3 payment-plans-bills,
# 4 payment-planner-page, 5 debt-plans, 6 projections, 7 investments
gh pr create --base main --head feature/<name> --fill
gh pr merge <number> --merge
git checkout main
git pull
cd backend
pytest            # expect 514 passing once all are merged
cd ..
```

If a merge shows conflicts, stop and send me the conflict output rather than resolving it blindly.

Then apply the docs and the quick housekeeping on a branch:

```powershell
git checkout -b chore/phase-4-docs-and-housekeeping
```

1. Append the Phase 4 blocks to `docs/DECISIONS.md`, `docs/ARCHITECTURE.md` and `docs/specs/payment-planner.md`, update `docs/PLAN.md` as in section 1 above, add `docs/phases/PHASE-4.md`, and append D42 to D47 above to `docs/DECISIONS.md`.
2. In `backend/app/db.py`, change `create_engine(..., echo=True)` to `echo=False`.
3. Install mypy and run it once to see where you stand:

```powershell
cd backend
pip install mypy
pip freeze | Select-String mypy      # add the version to your dev requirements if you keep them
mypy app
```

Do not fix mypy findings in this slice; send me the count and I will decide whether they belong in a later tidy.

```powershell
cd ..
git add -A
git commit -m "docs: Phase 4 docs and Phase 5 plan; chore: echo off"
gh pr create --base main --fill
gh pr merge --merge
git checkout main
git pull
git checkout -b feature/budgets-backend     # slice 5.1a starts here
```

Done when `main` has all of Phase 4, `pytest` passes on `main`, and the docs match the code.
