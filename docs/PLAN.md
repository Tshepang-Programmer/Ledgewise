# Ledgewise plan

Last updated 2026-12-16. Update the status table at the end of every phase or slice.

## Roadmap

| Phase | Goal | Mode | Status |
|---|---|---|---|
| 0 | Foundation: repo, Postgres, FastAPI skeleton, Alembic, pytest, React page calling the API | Mixed | Done |
| 1 | Auth, backend and UI: register, login (JWT), `/auth/me`, themed login and register pages | Mixed | Done |
| 2 | Categories: four classifications, nesting, lifecycle, customisation | Build, with explanation | Done |
| 3 | Transactions: the core feature | Build, with explanation | Done |
| 4 | Payment Planner: scheduled bills, debt repayments, investment contributions | Mixed | Done |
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
| **2.1 Foundations** (2.1a backend, 2.1b screen) | Category model with every spec attribute, migration, default categories at registration, a one-off script for the existing account, list/create/rename API (tests first), the four-section UI | A new user sees the defaults; you can create and rename categories in the browser; cross-user tests pass |
| **2.2 Lifecycle** | Archive (cascading to descendants), restore (cascading, parent first), delete of categories without transactions, Archived/All filter | Archived categories are hidden by default and restorable; deletion refuses when unsafe |
| **2.3 Hierarchy** | Parents and children, classification inheritance, cycle prevention, tree view with expand/collapse | Invalid parents and cycles are rejected by tests; the tree works in the UI |
| **2.4 Customisation** | Icon, colour and description editing, reordering, search, saved display preferences | The edit dialog works as in the mockup; order and view settings persist |

**Phase 2 was finished on 2026-12-10** (all slices 2.0 to 2.4 done, 101 backend tests passing). Slice 2.4 delivered the edit dialog, drag-and-drop reordering (arrows were tried and removed) and search. Saved display preferences cover open sections, open parents and the filter. Delete-with-transactions waits for Phase 3.

Slice 2.1a (backend) was finished on 2026-12-08: categories table with two partial unique indexes and a CHECK on classification, 26 default categories at registration, list/create/rename API, provisioning script, 22 tests. Slice 2.1b adds the four-section screen.

Slice 2.0 was finished on 2026-12-07: routing with login guards, the sidebar shell with placeholder pages, the account menu (`useDismiss`) and a mobile navigation drawer built on `<dialog>` (D22).

## Phase 3: Transactions (reference in `docs/specs/transactions.md`)

| Slice | Delivers | Done when |
|---|---|---|
| **3.1 Foundations** | Transaction model and migration, create, list and read API, owner scoping, category checks | Cross-user and invalid-input tests pass |
| **3.2 Edit and delete** | Partial-update `PATCH`, hard `DELETE`, the "don't re-validate an unchanged archived category" rule | You can change every field and delete, and other users can't |
| **3.3 Screen** | Transactions page: day groups, add and edit dialog (direction toggle plus a positive amount), delete confirmation, red and green amounts | Add, edit and delete work in the browser in all three themes |
| **3.4 Filters and pagination** | Server-side filters (date range, category with subcategories, uncategorised, money in or out, search), `{items, total}` pages, filter bar, Load more, filters in the URL | Each filter and combination is covered by tests and works in the UI |
| **3.5 Category delete choice** | `GET /categories/{id}/impact`, `DELETE ...?transactions=keep\|delete`, the delete dialog with count and typed confirmation | A category with transactions can only be deleted after a choice, and nothing else is touched |

**Phase 3 was finished on 2026-12-12** (209 backend tests passing). The old "can't be deleted yet" guard from 3.1 was replaced by the delete choice in 3.5.

Decisions made along the way are D29 to D31. The open Debt and Investment question was closed with a default (D31): a kept transaction is classified by its sign like any other. Debt and investment categories still describe activity without deciding accounting treatment (loan principal versus interest, contributions versus returns); settle that with the Payment Planner's needs in Phase 4.

## Phase 4: Payment Planner (spec in `docs/specs/payment-planner.md`)

| Slice | Delivers | Status |
|---|---|---|
| **4.1 Bills** | Plans with schedules (weekly, fortnightly, monthly, quarterly, yearly), optional end date, upcoming and overdue list, mark paid (creates a transaction), skip, undo skip, per-plan counts; the Payment Planner page; a calendar with day, week, month and year views | Done |
| **4.2 Debt plans** | Principal, rate, term, instalment; amortisation schedule; rate changes with effective dates; two repayment modes (keep end date or keep instalment); interest and principal tracking; loan preview | Done |
| **4.3 Projections** | Extra-payment what-if (shorter term versus lower instalment); interest-rate what-if; bill price what-if over 12 months; assumptions shown; nothing is saved | Done |
| **4.4 Investment contributions** | Contribution plans tracked like bills, in the Investments section; no growth projections | Done |

**Phase 4 was finished on 2026-12-16** (514 backend tests passing). Decisions D32 to D41. The handoff summary is `docs/phases/PHASE-4.md`.

Not built (backlog): a per-plan payment history view; undoing a paid payment; editing a recorded payment; investment growth projections (Phase 6 or later).

## Later phases (notes)
- **5 Budgets and savings goals:** monthly limit per category versus actual spending (monthly only at first; decide on rollover). Savings goals with contributions (decide whether a contribution is a transaction). Open question carried from Phase 4: do planned bills that are still unpaid count against a budget as committed money, or only once paid? Debt and Investment transactions are classified by sign (D31); a budget needs a rule for them too.
- **6 Personal analytics:** SQL aggregation (`group_by`, `func.sum`), one focused chart at a time, CSV export. Investment growth projections are deferred to here or later.
- **7 Hardening:** consistent error responses, edge-case validation, coverage gaps, login rate limiting, CORS and secrets review, move the token from `localStorage` to an httpOnly cookie, rotate secrets.
- **8 Azure:** likely Azure Database for PostgreSQL, App Service or Container Apps for the API, Static Web Apps for the frontend, Key Vault for secrets. Decide on Docker and CI here, and on scheduled jobs if reminders are wanted.
- **9 to 11:** add `workspace_id`, create a personal workspace for each existing user, copy ownership across and switch queries to it; then roles, departments, expense workflow with audit trail, enterprise analytics.

## Housekeeping (open)
- [ ] Move the virtual environment inside the project (`backend/.venv`) and add it to `.gitignore`. It currently lives outside the repo.
- [ ] Replace the weak `JWT_SECRET` in `.env` with a random one (see README).
- [ ] Confirm `.env.example` lists every variable.
- [x] Merge `feature/auth-frontend` into `main`.
- [ ] Merge the open feature branches into `main` through pull requests (no direct commits to main). Suggested order: `feature/category-customisation`, `feature/transactions`, `feature/payment-plans-bills`, `feature/payment-planner-page`, `feature/debt-plans`, then the branches for the calendar, projections and investments. Start Phase 5 on a fresh branch afterwards.
- [ ] Tidy: move the shared `.cat-input` and `.cat-button` styles out of `CategorySection.css` into a shared forms stylesheet; set `echo=False` on the SQLAlchemy engine; deduplicate the test helpers (`auth_headers`, `create_category`, `add`) that are now copied across seven test files into `conftest.py`; merge the `.tx-*` and `.cat-*` button and input styles into one shared stylesheet.
- [ ] The "Today" and "Yesterday" labels on the Transactions page are worked out when the list loads, so a page left open past midnight shows stale labels until it reloads.
- [ ] Install mypy in the dev environment (`pip install mypy`, with a dev requirements file if there is one) and run `mypy app` before each merge.
- [ ] Optional, and only after asking: delete the stale remote branch `Laptop/feature/categories`.
- [x] Docs copied into the repo and committed.
