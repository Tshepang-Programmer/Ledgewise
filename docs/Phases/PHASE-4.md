<!-- docs/phases/PHASE-4.md -->
# Phase 4: Payment Planner (done)
 
**Result:** 514 backend tests passing. Bills, loans and investment contributions that repeat; a calendar; pay and skip; loan schedules; what-if tools.
 
## What exists
- **Plans:** `payment_plans` (type bill, debt or investment), `plan_payments` (only paid and skipped rows), `debt_terms`, `debt_rate_changes`. A plan stores its rule, not its dates (D19/D32).
- **Backend:** `services/schedule.py` (due-date rules), `services/amortisation.py` (pure loan maths), `services/payment_plans.py` (Timeline, stats, pay and skip, projections), `routers/payment_plans.py`.
- **Endpoints (all under `/payment-plans`):** list/create/get/patch/delete; `/upcoming`; `/calendar?from&to`; `/debt-preview`; `/debts`; `/{id}/payments`; `/{id}/skips`; `/{id}/debt`; `/{id}/amortisation`; `/{id}/rate-changes`; `/{id}/projections/extra-payment|rate|price`.
- **Frontend:** `PaymentPlannerPage` (calendar and list), `PlanDialog`, `DebtDialog`, `RateDialog` (+ `RatePreview`), `PayDialog`, `ExtraPaymentDialog`, `PriceDialog`, `AmortisationTable`, calendar views.
- **Decisions:** D32 to D41 in `docs/DECISIONS.md`.
 
## Rules that carried through
- Money is integer cents; rates are basis points; never floats.
- "Today" is Africa/Johannesburg (fixed UTC+2); tests fix it with the `today` fixture (15 Dec 2026).
- Services flush, routers commit (D23). Another user's resource returns 404 (D7).
- Paying creates a negative transaction in the plan's category (D15).
 
## Open items
See "Not built" in `docs/specs/payment-planner.md`, plus the housekeeping list in `docs/PLAN.md`.
 