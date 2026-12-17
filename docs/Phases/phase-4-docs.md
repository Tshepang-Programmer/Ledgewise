<!-- docs/phase-4-docs-to-append.md : NOT a repo doc itself. Copy each block to the bottom of the file named above it. Keep the rest of each file. -->

## 1. Append to docs/DECISIONS.md

### D32. A plan stores its rule, not its dates (D19 in practice)
Only paid and skipped payments are rows. Upcoming, overdue and calendar items are computed from the rule and "today" (Africa/Johannesburg, fixed UTC+2). Trade-off: every view recomputes; in return there is nothing to keep in sync when a plan is edited.

### D33. Bills and loans share one table; loan terms live beside it
`payment_plans` holds both (`plan_type` bill or debt). Loan-only data is in `debt_terms` (one row per plan) and `debt_rate_changes`. Trade-off: one join for loans, but bills stay simple and the calendar, pay and skip code is shared.

### D34. A Timeline hides the difference between bills and loans
The service builds a `Timeline` (end date, amount per due date, schedule rows). Bills are flat; loans take both from the amortisation schedule. Upcoming, calendar, pay defaults, due-date checks and stats all read the Timeline.

### D35. Loan maths is a pure module
`services/amortisation.py` has no database and no clock. Monthly compounding, `Decimal`, round half up per period, rates in basis points. Test vectors: R1,000,000 at 11.75% over 240 months = R10,837.07; R100,000 at 12% over 12 months = R8,884.88. Rounding is absorbed by a payment only within a small tolerance (R0.10 per month of term), so a skipped month can never be hidden by the last payment. A schedule stops if the balance passes 100x the principal (the loan is never repaid).

### D36. Loan terms lock once a payment or skip exists
Principal, rate and term can only be edited before any payment or skip (409 afterwards). The repayment mode can always change. A rate change must be dated after the first payment. Trade-off: less flexible, but the history can never disagree with the schedule.

### D37. A category in use by a plan cannot be deleted
`ON DELETE RESTRICT` plus a friendly 409. Deleting a plan keeps the transactions it created.

### D38. What-if projections are read-only
`GET /payment-plans/{id}/projections/extra-payment` rebuilds the schedule with extra payments added and returns the outcome next to the real schedule. It saves nothing. A one-off lump sum gives two outcomes (finish sooner, or a lower instalment with the same end date); a monthly extra gives one. Extras only land on still-scheduled dates.

### D39. The rate what-if replaces a real change on the same day
`GET /payment-plans/{id}/projections/rate` rebuilds the schedule with one hypothetical rate change. If a real change already starts that day it is swapped out for the what-if only. The instalment shown is the first one on or after the change date (not the next one due, which may come before it).

### D40. The price what-if is for bills only, over 12 months
`GET /payment-plans/{id}/projections/price` counts the due dates in the 12 months from a chosen date (default today) that are not already paid or skipped, at the current and the new price. A loan's cost comes from its schedule, so loans return 409.

### D41. An investment contribution is a bill-like plan in the Investments section
`plan_type="investment"`, created through the normal plan endpoint (loans keep their own). Its category must be an active Investments category. Paying it records a negative transaction (money out, D15). No new tables. Growth projections stay out of scope.

## 2. Append to docs/ARCHITECTURE.md

### Payment planner (Phase 4)
- Tables: `payment_plans`, `plan_payments`, `debt_terms`, `debt_rate_changes`.
- Backend: `services/schedule.py` (due-date rules), `services/amortisation.py` (loan maths), `services/payment_plans.py` (Timeline, stats, pay/skip, projections), `routers/payment_plans.py`.
- Route order matters: fixed paths (`/upcoming`, `/calendar`, `/debt-preview`, `/debts`) are declared before `/{plan_id}`.
- Projections (read-only, nothing saved): extra payment and rate what-ifs for loans, price what-if for bills; all under `/payment-plans/{id}/projections/...`.
- Frontend: `PaymentPlannerPage` owns the data. Calendar views (day, week, month, year), `PlanDialog`, `DebtDialog`, `RateDialog`, `PayDialog`, `ExtraPaymentDialog`, `RatePreview` (inside `RateDialog`), `PriceDialog`, `AmortisationTable`.

## 3. Append to docs/specs/payment-planner.md

### Built in Phase 4
Bills and investment contributions; pay and skip; unskip; calendar with four views; loans with an amortisation schedule, rate changes and two repayment modes; loan preview; what-ifs for extra payments, a new rate and a new bill price.

### Not built (moved to later phases or the backlog)
- Per-plan payment history view
- Undoing a paid payment; editing a recorded payment
- Investment growth projections
- Dashboard and budget handling of planned bills (Phase 5)
- How kept Debt/Investment transactions are classified when their category is deleted

## 4. Update docs/PLAN.md

Mark **Phase 4 done**: 4.1 bills and calendar, 4.2 loans, 4.3 what-ifs (extra payment, rate, price), 4.4 investment contributions. 514 backend tests passing at the end of the phase. Carry the "Not built" list above into the backlog.

Housekeeping (still open before or alongside Phase 5):
- Set `echo=False` on the SQLAlchemy engine.
- Replace the weak `JWT_SECRET`.
- Move the venv inside the project; confirm `.env.example`.
- Merge the open feature branches into `main` via PRs (suggested order: category-customisation, transactions, payment-plans-bills, payment-planner-page, debt-plans, then the projections and investments branches).
- Deduplicate test helpers; merge the copied `.cat-*`, `.tx-*`, `.pp-*` styles into one shared stylesheet.
- "Today" labels go stale past midnight.
- Optionally delete the stale remote branch `Laptop/feature/categories` (ask first).
- Install mypy in the dev environment and add a `mypy.ini` if it needs one.
