# Payment Planner specification (Phase 4)

**Version:** 1.0
**Status:** Agreed for planning (2026-12-06). Built after Transactions (Phase 3).
**Scope:** Personal use, ZAR only, owned by the user (`user_id`).

## Objective
Plan and track scheduled payments: bills, debt repayments and investment contributions. Show what is upcoming and overdue, record payments as real transactions, and, for debt, help the user see how interest changes and extra payments affect the loan. The planner is part of the first prototype.

## Plan types
- **Bill:** a recurring payment (rent, insurance, subscriptions). Category from Expenses.
- **Debt repayment:** a loan with a balance, interest rate and instalment. Category from Debt.
- **Investment contribution:** a recurring amount put into an investment. Category from Investments.

Every plan requires a category from the matching section, because a paid payment creates a transaction with that category.

## Schedules (decided: D19)
- Repeat patterns: weekly, fortnightly, monthly, quarterly, yearly. Monthly plans use a day of the month; if the month is shorter (for example the 31st), the last day of that month is used.
- A start date and an optional end date. Plans without an end date are ongoing.
- A plan stores its rule, not its future dates. Upcoming and overdue payments are calculated on request. Only paid and skipped payments are stored.
- Due dates are plain dates. "Today" means Africa/Johannesburg.
- There are no email or push reminders in the prototype; the in-app list is the reminder.

## Upcoming and overdue
- A due date before today with no payment recorded is **overdue**, including dates before a plan was created if the start date is in the past.
- A payment can be **skipped** without being paid. Skipped payments are recorded and no longer overdue.
- One due date has one payment. The actual amount may differ from the planned amount; partial payments are not tracked separately.

## Marking a payment paid
Creates a transaction for the **actual amount and date** paid, in the plan's category, as money out (negative, D15). The payment record links to the transaction. For a debt plan the transaction is a single entry for the full amount paid; the plan tracks the principal and interest split itself (D20).

## What each plan shows
- The payment schedule.
- Payments completed (count).
- Amount actually paid (total).
- Next due date.
- Remaining payments, **only for plans with an end date**. Ongoing plans instead show counts for a selected period (for example this month or this year).

## Debt plans
Attributes: starting balance, annual interest rate, term or instalment, start date.
- **Rate changes** are recorded with an effective date. The history is kept.
- On a rate change the instalment is recalculated to keep the same end date by default. A per-plan setting keeps the instalment fixed and lets the term change instead (D20).
- Each payment is split into interest and principal using the rate in force; the remaining balance follows from that.
- Initiation and monthly service fees are ignored. A monthly service fee can be a separate bill plan.

## Projections (slice 4.3)
Estimates only. Every result lists its assumptions (rate, compounding, fees ignored, rounding, rate held constant unless changes are entered).
- **Extra payments:** the user adds an extra amount (one-off or recurring) and compares two outcomes: **shorten the remaining term** (same instalment) or **lower the future instalment** (same end date), subject to loan terms.
- **Loan interest changes:** project the effect of a rate change on instalment or term.
- **Bill price changes:** project the effect of a bill's amount changing from a date.
- Investment growth projections are **not** in the prototype.

### Calculation rules (D20)
- Monthly compounding: monthly rate is the annual rate divided by 12.
- `Decimal` arithmetic, rounded to cents each period (half up). The last instalment absorbs rounding.
- Test vectors for the instalment formula:
  - R1,000,000 at 11.75% over 240 months: R10,837.07 per month.
  - R100,000 at 12% over 12 months: R8,884.88 per month.
- Real lenders often use daily interest, so results can drift slightly from a statement. Show this in the assumptions.

## Slices
| Slice | Delivers | Done when |
|---|---|---|
| 4.1 Bills | Plan model, schedule calculation, upcoming and overdue list, mark paid, skip, counts | A monthly bill appears as upcoming, becomes overdue, and marking it paid creates the right transaction |
| 4.2 Debt plans | Debt attributes, amortisation, rate changes with effective dates, balance tracking | The test vectors match; a rate change recalculates correctly |
| 4.3 Projections | Extra-payment comparison, interest and price-change projections, assumptions panel | Both extra-payment outcomes are correct against hand-checked examples |
| 4.4 Investment contributions | Contribution plans tracked like bills | A contribution plan produces upcoming payments and transactions in an Investments category |

## Tests required
- Isolation: user A cannot see or change user B's plans or payments (404).
- Schedule maths: each repeat pattern, month-end handling, end dates, plans starting in the past.
- Paying: the transaction has the actual amount, date, category and sign; paying twice for one due date is refused.
- Debt: the two test vectors; rate change in both modes; balance reaches zero at the end.
- Projections: results for both extra-payment outcomes against worked examples.
- Auth: every endpoint rejects missing and invalid tokens.

## Open items
- How Debt and Investment transactions are classified when kept after their category is deleted (Phase 3, D13).
- Whether bills should appear on the Dashboard as an "upcoming payments" summary (decide when building the dashboard).
- Whether budgets (Phase 5) count planned bills ahead of time.

## Built in Phase 4
Bills and investment contributions; pay and skip; unskip; calendar with four views; loans with an amortisation schedule, rate changes and two repayment modes; loan preview; what-ifs for extra payments, a new rate and a new bill price.
 
## Not built (moved to later phases or the backlog)
- Per-plan payment history view
- Undoing a paid payment; editing a recorded payment
- Investment growth projections
- Dashboard (Phase 6, D47). Budget handling of planned bills is built in Phase 5 (D45).
- How kept Debt/Investment transactions are classified when their category is deleted
 