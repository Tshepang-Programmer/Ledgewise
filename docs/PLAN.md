# Ledgewise plan

Last updated 2026-12-06. Update the status table at the end of every phase or slice.

## Roadmap

| Phase | Goal | Mode | Status |
|---|---|---|---|
| 0 | Foundation: repo, Postgres, FastAPI skeleton, Alembic, pytest, React page calling the API | Mixed | Done |
| 1 | Auth, backend and UI: register, login (JWT), `/auth/me`, themed login and register pages | Mixed | Done |
| 2 | Categories: four classifications, nesting, lifecycle, customisation | Build, with explanation | In progress (slice 2.0 done; slice 2.1 next) |
| 3 | Transactions: the core feature | Build, with explanation | |
| 4 | Payment Planner: scheduled bills, debt repayments, investment contributions | Mixed | New |
| 5 | Budgets and savings goals | Mixed | |
| 6 | Personal analytics: summaries, dashboard, charts, CSV export | Mixed | |
| 7 | Hardening: make it safe to trust with real data | Mixed | |
| 8 | Azure deployment: personal v1 live | Build, with explanation | |
| 9 | Workspaces and organisations: memberships, roles, invitations | | |
| 10 | Enterprise finance: departments, employee expenses, approvals | | |
| 11 | Enterprise analytics and reporting | | |

Rough effort at about two hours a day: Phases 2 to 8 are around 35 sessions, with the Payment Planner the largest addition (roughly the size of Categories); Phases 9 to 11 are around 30 to 40 more. These are estimates, and frontend work tends to run over.

Enterprise work (9 to 11) starts only after a personal v1 is deployed and in daily use.

## Phase 2: Categories (spec in `docs/specs/categories.md`)

| Slice | Delivers | Done when |
|---|---|---|
| **2.0 Signed-in shell** | Routing, sidebar navigation (Dashboard, Transactions, Payment Planner, Categories, Budgets, Savings Goals, Analytics, with only Categories live), account menu with logout, empty placeholder pages | You can log in, land in the shell, switch pages and log out; works in all three themes |
| **2.1 Foundations** | Category model with every spec attribute, migration, default categories at registration, a one-off script for the existing account, list/create/rename API (tests first), the four-section UI | A new user sees the defaults; you can create and rename categories in the browser; cross-user tests pass |
| **2.2 Lifecycle** | Archive (cascading to descendants), restore (cascading, parent first), delete of categories without transactions, Archived/All filter | Archived categories are hidden by default and restorable; deletion refuses when unsafe |
| **2.3 Hierarchy** | Parents and children, classification inheritance, cycle prevention, tree view with expand/collapse | Invalid parents and cycles are rejected by tests; the tree works in the UI |
| **2.4 Customisation** | Icon, colour and description editing, reordering, search, saved display preferences | The edit dialog works as in the mockup; order and view settings persist |

Slice 2.0 is a proposal that follows from the UI spec: the categories screen lives inside the sidebar shell, and the frontend currently has only the login and register pages.

## Phase 3: Transactions
`user_id`, signed `amount_cents` (negative is money out, D15), date, description, and an optional category (`ON DELETE SET NULL`). Index for listing by date. Filters (date range, category) and pagination. Add/edit form.

Also in this phase:
- The delete-category dialog: delete the linked transactions (count and typed confirmation) or keep them uncategorised (D13, D16).
- **Open:** how kept Debt and Investment transactions are classified. The sign rule applies only to kept Income and Expense transactions.
- Debt and investment categories describe activity but don't decide accounting treatment (loan principal versus interest, contributions versus returns). Settle this with the Payment Planner's needs in mind.

## Phase 4: Payment Planner (spec in `docs/specs/payment-planner.md`)

| Slice | Delivers |
|---|---|
| **4.1 Bills** | Plans with schedules (weekly, fortnightly, monthly, quarterly, yearly), optional end date, upcoming and overdue list, mark paid (creates a transaction), skip, per-plan counts |
| **4.2 Debt plans** | Balance, rate, term, instalment; rate changes with effective dates; interest and principal tracking |
| **4.3 Projections** | Extra-payment projections comparing a shorter term with a lower instalment; loan interest changes and bill price changes; assumptions shown |
| **4.4 Investment contributions** | Contribution plans tracked like bills; no growth projections |

## Later phases (notes)
- **5 Budgets and savings goals:** monthly limit per category versus actual spending (monthly only at first; decide on rollover). Savings goals with contributions (decide whether a contribution is a transaction).
- **6 Personal analytics:** SQL aggregation (`group_by`, `func.sum`), one focused chart at a time, CSV export. Investment growth projections are deferred to here or later.
- **7 Hardening:** consistent error responses, edge-case validation, coverage gaps, login rate limiting, CORS and secrets review, move the token from `localStorage` to an httpOnly cookie, rotate secrets.
- **8 Azure:** likely Azure Database for PostgreSQL, App Service or Container Apps for the API, Static Web Apps for the frontend, Key Vault for secrets. Decide on Docker and CI here, and on scheduled jobs if reminders are wanted.
- **9 to 11:** add `workspace_id`, create a personal workspace for each existing user, copy ownership across and switch queries to it; then roles, departments, expense workflow with audit trail, enterprise analytics.

## Housekeeping (open)
- [ ] Move the virtual environment inside the project (`backend/.venv`) and add it to `.gitignore`. It currently lives outside the repo.
- [ ] Replace the weak `JWT_SECRET` in `.env` with a random one (see README).
- [ ] Confirm `.env.example` lists every variable.
- [ ] Merge `feature/auth-frontend` into `main` and create `feature/categories` if not done.
- [ ] Copy these docs into the repo and commit them on a `feature/docs-refresh` branch, merging with the existing `docs/PLAN.md` first.
