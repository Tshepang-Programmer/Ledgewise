<!-- docs/PLAN.md -->
# Ledgewise plan

Last updated 2026-12-17. Update the status table at the end of every phase or slice.

## Roadmap

| Phase | Goal | Mode | Status |
|---|---|---|---|
| 0 | Foundation: repo, Postgres, FastAPI skeleton, Alembic, pytest, React page calling the API | Mixed | Done |
| 1 | Auth, backend and UI: register, login (JWT), `/auth/me`, themed login and register pages | Mixed | Done |
| 2 | Categories: four classifications, nesting, lifecycle, customisation | Build, with explanation | Done |
| 3 | Transactions: the core feature | Build, with explanation | Done |
| 4 | Payment Planner: scheduled bills, debt repayments, investment contributions | Mixed | Done |
| 5 | Budgets and savings goals | Mixed | In progress |
| 6 | Personal analytics: summaries, dashboard, charts, CSV export | Mixed | |
| 7 | Hardening: make it safe to trust with real data | Mixed | |
| 8 | Azure deployment: personal v1 live | Build, with explanation | |
| 9 | Workspaces and organisations: memberships, roles, invitations | | |
| 10 | Enterprise finance: departments, employee expenses, approvals | | |
| 11 | Enterprise analytics and reporting | | |

Rough effort at about two hours a day: Phases 5 to 8 are around 20 more sessions (frontend work tends to run over); Phases 9 to 11 are around 30 to 40 more. These are estimates.

Enterprise work (9 to 11) starts only after a personal v1 is deployed and in daily use.

Each phase from 5 onwards is worked in its own chat, with a markdown handoff file in `docs/phases/`.

## Phase 2: Categories (spec in `docs/specs/categories.md`)

| Slice | Delivers | Done when |
|---|---|---|
| **2.0 Signed-in shell** | Routing, sidebar navigation (Dashboard, Transactions, Payment Planner, Categories, Budgets, Savings Goals, Analytics, with only Categories live), account menu with logout, empty placeholder pages | You can log in, land in the shell, switch pages and log out; works in all three themes |
| **2.1 Foundations** (2.1a backend, 2.1b screen) | Category model with every spec attribute, migration, default categories at registration, a one-off script for the existing account, list/create/rename API (tests first), the four-section UI | A new user sees the defaults; you can create and rename categories in the browser; cross-user tests pass |
| **2.2 Lifecycle** | Archive (cascading to descendants), restore (cascading, parent first), delete of categories without transactions, Archived/All filter | Archived categories are hidden by default and restorable; deletion refuses when unsafe |
| **2.3 Hierarchy** | Parents and children, classification inheritance, cycle prevention, tree view with expand/collapse | Invalid parents and cycles are rejected by tests; the tree works in the UI |
| **2.4 Customisation** | Icon, colour and description editing, reordering, search, saved display preferences | The edit dialog works as in the mockup; order and view settings persist |

**Phase 2 was finished on 2026-12-10** (all slices 2.0 to 2.4 done, 101 backend tests passing). Slice 2.4 delivered the edit dialog, drag-and-drop reordering (arrows were tried and removed) and search. Saved display preferences cover open sections, open parents and the filter. Delete-with-transactions waited for Phase 3.

Slice 2.1a (backend) was finished on 2026-12-08: categories table with two partial unique indexes and a CHECK on classification, 26 default categories at registration, list/create/rename API, provisioning script, 22 tests. Slice 2.1b added the four-section screen.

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

Decisions made along the way are D29 to D31. The open Debt and Investment question was closed with a default (D31): a kept transaction is classified by its sign like any other. How kept Debt and Investment transactions are classified when their category is deleted is still not settled (see the backlog).

## Phase 4: Payment Planner (spec in `docs/specs/payment-planner.md`, handoff in `docs/phases/PHASE-4.md`)

| Slice | Delivers | Done when |
|---|---|---|
| **4.1 Bills and calendar** | Plans with schedules (weekly, fortnightly, monthly, quarterly, yearly), optional end date, upcoming and overdue list, mark paid (creates a transaction), skip, per-plan counts, a calendar with day, week, month and year views | Done |
| **4.2 Debt plans** | Balance, rate, term, instalment; rate changes with effective dates; amortisation schedule with interest and principal | Done |
| **4.3 What-ifs** | Extra-payment projection (shorter term versus lower instalment), rate what-if, bill price what-if; read-only, assumptions shown | Done |
| **4.4 Investment contributions** | Contribution plans tracked like bills; no growth projections | Done |

**Phase 4 was finished on 2026-12-16** (514 backend tests passing). Decisions D32 to D41.

## Phase 5: Budgets and savings goals (spec in `docs/specs/budgets.md`, written in 5.1a)

| Slice | Delivers | Done when |
|---|---|---|
| **5.0 Housekeeping and Phase 4 docs** | Feature branches merged into `main`, Phase 4 docs applied, `echo=False`, mypy installed | `main` has all of Phase 4, tests pass there, docs match the code |
| **5.1a Budgets backend** | `budgets` model and migration, month service (limit, spent, planned, remaining, percent), CRUD, tests first | `GET /budgets?month=2026-12` returns correct figures; tests pass |
| **5.1b Budgets screen** | Month picker, spent and planned progress bar, set/edit/remove limit, click-through to filtered Transactions | The bar moves when a transaction is added or a bill is paid, in all three themes |
| **5.2a Savings goals backend** | `savings_goals`, `savings_contributions`, progress computed on read, tests first | Cross-user tests pass; a contribution never creates a transaction |
| **5.2b Savings goals screen** | Goal cards, contribute dialog, history, archive | Add, contribute and archive work in the browser |
| **5.3 Wrap-up** | Budget summary line, "needed per month" on goals, docs, `docs/phases/PHASE-5.md` | Docs and code match |

Decisions D42 to D47 were agreed before 5.1a: monthly budgets with no rollover, spent computed and net of refunds, one standing limit per category, planned bills shown separately from spent, savings contributions kept apart from transactions, and the dashboard staying in Phase 6.

## Later phases (notes)
- **6 Personal analytics:** SQL aggregation (`group_by`, `func.sum`), one focused chart at a time, the dashboard, CSV export. Investment growth projections are deferred to here or later.
- **7 Hardening:** consistent error responses, edge-case validation, coverage gaps, login rate limiting, CORS and secrets review, move the token from `localStorage` to an httpOnly cookie, rotate secrets.
- **8 Azure:** likely Azure Database for PostgreSQL, App Service or Container Apps for the API, Static Web Apps for the frontend, Key Vault for secrets. Decide on Docker and CI here, and on scheduled jobs if reminders are wanted.
- **9 to 11:** add `workspace_id`, create a personal workspace for each existing user, copy ownership across and switch queries to it; then roles, departments, expense workflow with audit trail, enterprise analytics.

## Backlog (not built)
From Phase 4:
- Per-plan payment history view.
- Undoing a paid payment; editing a recorded payment.
- Investment growth projections.
- How kept Debt and Investment transactions are classified when their category is deleted.

## Housekeeping (open)
- [ ] Merge the open feature branches into `main` through pull requests, in this order: category-customisation, transactions, payment-plans-bills, payment-planner-page, debt-plans, then the projections and investments branches (slice 5.0). No direct commits to `main`.
- [ ] Set `echo=False` on the SQLAlchemy engine (5.0).
- [ ] Install mypy in the dev environment and add a `mypy.ini` if it needs one (5.0).
- [ ] Replace the weak `JWT_SECRET` in `.env` with a random one (see README).
- [ ] Move the virtual environment inside the project (`backend/.venv`) and add it to `.gitignore`. It currently lives outside the repo.
- [ ] Confirm `.env.example` lists every variable.
- [ ] Deduplicate the test helpers (`auth_headers`, `create_category`, `add`) that are copied across many test files into `conftest.py`.
- [ ] Merge the copied `.cat-*`, `.tx-*` and `.pp-*` styles into one shared stylesheet (including the shared `.cat-input` and `.cat-button` styles now in `CategorySection.css`).
- [ ] The "Today" and "Yesterday" labels on the Transactions page are worked out when the list loads, so a page left open past midnight shows stale labels until it reloads.
- [ ] Optional, and only after asking: delete the stale remote branch `Laptop/feature/categories`.
- [x] Merge `feature/auth-frontend` into `main`.
- [x] Docs copied into the repo and committed.
