# Architecture notes

How Ledgewise is organised, and why. Last updated 2026-12-16 (after the Payment Planner). Update this file in the same branch as any change to the structure, and say why.

## The big picture
```
Browser (React + TypeScript)  --HTTP/JSON-->  FastAPI  --SQLAlchemy-->  PostgreSQL
 frontend/                                    backend/                   ledgewise (dev)
                                                                         ledgewise_test (tests)
```
One repository, two apps (a monorepo). They deploy and run separately and only talk through the API, so either can change without touching the other's internals. A single repo keeps docs, branches and commits together, which suits one developer.

## Backend (`backend/`)
```
backend/
  app/
    main.py          creates the FastAPI app, CORS, mounts routers
    config.py        settings read from .env (database URL, JWT secret, ...)
    db.py            engine, session factory, Base, get_db dependency
    security.py      password hashing and JWT creation (pure functions)
    dependencies.py  get_current_user: who is making this request?
    models/          SQLAlchemy tables (user.py, category.py, transaction.py, payment_plan.py)
    schemas/         Pydantic request and response shapes
    routers/         HTTP endpoints, one file per resource (auth.py, categories.py, transactions.py, payment_plans.py)
    services/        owner-scoped queries and business rules (categories.py, transactions.py, payment_plans.py),
                     plus two pure modules with no database or clock: schedule.py (due-date rules) and amortisation.py (loan maths)
  migrations/        Alembic: env.py and versions/ (one file per schema change)
  scripts/           one-off maintenance scripts, run as `python -m scripts.<name>`
  tests/             pytest; conftest.py builds the test database
  ruff.toml          lint and format rules
  pytest.ini         test paths
```

### Why it is split this way
- **Models and schemas are separate on purpose.** A model describes a database table; a schema describes what the API accepts and returns. If they were one class, adding a column would silently change the API, and the password hash could leak into a response. Keeping them apart means `UserRead` simply has no `hashed_password` field.
- **Routers do only HTTP work.** They read the request, call logic, and shape the response. Anything reusable (hashing, tokens) lives in plain functions in `security.py`, which can be tested without a web server.
- **`dependencies.py` holds things FastAPI injects.** `get_db` hands each request a database session and closes it afterwards. `get_current_user` turns the `Authorization` header into a `User`. Endpoints declare what they need and don't build it themselves, and tests can swap either one out (`dependency_overrides`).
- **`config.py` is the only file that reads `.env`.** Secrets stay out of code, and a missing setting fails at startup, not mid-request.
- **Alembic owns the schema.** The database is never edited by hand, so any environment (your laptop, a test database, Azure later) can be rebuilt by running the migrations in order.

### How a protected request flows
1. The browser sends `Authorization: Bearer <token>`.
2. FastAPI runs `get_current_user`: it decodes the token, reads the user ID from `sub`, loads that user, and answers 401 if anything is wrong. All failures give the same 401, so nothing reveals why.
3. The router receives the `User` and queries only that user's rows. Ownership comes from this one place and never from the request body or URL (D1).
4. The route returns a Pydantic schema, not a model.

### Tests
- A separate `ledgewise_test` database, so tests never touch development data.
- `conftest.py` builds tables from `Base.metadata`. That is why every model must be imported there (and in `migrations/env.py`): a model nothing imports is invisible to both.
- Every endpoint has tests, and every user-owned resource has cross-user tests.

### The services layer (added in slice 2.1)
- `app/services/<resource>.py` holds owner-scoped query and business-rule functions (for example "get this user's category or 404"). Routers call these, so the ownership rule exists once per resource. It also keeps the Phase 9 move to workspaces to a few files.
- Services flush but never commit: the router owns the transaction (D23).
- Default-category provisioning runs inside the registration transaction, so a new user never exists without categories (D24).

## Frontend (`frontend/src/`)
```
main.tsx           mounts the app: providers wrap everything
errors.ts          errorMessage(): the API's message, or a fallback
categoryTree.ts    buildTree(): groups one section into parents, children, filter and search
categoryStyles.ts  the icon and colour keys offered in the edit dialog
categoryOptions.ts the grouped "Parent › Child" list used by category selects
money.ts           parseRand (text to cents) and formatRand; the only place money is converted
transactionGroups.ts  groups the transaction list into days ("Today", "Tue, 1 Dec 2026")
planDates.ts       plan wording and date helpers; calendarDates.ts builds calendar grids
rates.ts           parseRate and formatRate (rates travel as whole basis points)
loanModes.ts       the wording for the two loan repayment modes
App.tsx            the route table and the two guards (RequireAuth, PublicOnly)
api.ts             the ONLY place that talks to the backend
nav.ts             sidebar items; also generates the routes
index.css          design tokens (CSS variables) and global styles
auth/
  AuthContext.ts   the context and the useAuth() hook
  AuthProvider.tsx who is logged in; loading, login refresh, logout
theme/             Light / Dark / System, remembered between visits
components/        reusable pieces, each with its CSS beside it
  AppShell, Sidebar, AccountMenu, Icon, Logo, CardLayout, TextField,
  SubmitButton, LinkButton, ThemeSelector,
  CategoryIcon, CategoryRow, CategorySection, AddCategoryForm,
  EditCategoryDialog, DeleteCategoryDialog,
  TransactionRow, TransactionDialog, TransactionFilterBar,
  PlanRow, DebtRow, DueRow, PlanDialog, DebtDialog, RateDialog, RatePreview,
  PayDialog, ExtraPaymentDialog, PriceDialog, AmortisationTable,
  PlannerCalendar and the Calendar Day, Week, Month and Year views
hooks/             useFormSubmit, useDismiss (close a popup on an outside
                   press or Escape), useLocalStorageState (a useState that
                   remembers its value between visits)
pages/             one component per screen (LoginPage, RegisterPage,
                   PlaceholderPage, later CategoriesPage ...)
```

### Why it is split this way
- **`api.ts` is the single gateway.** One `request()` function adds the token, turns error responses into `ApiError`, and handles empty responses. Pages never call `fetch` themselves, so changing how errors or tokens work is a one-file change.
- **Pages, components, hooks.** A page is a screen that owns its data. A component is a reusable piece that receives everything through props. A hook shares behaviour (like form submission state) without sharing markup.
- **Auth lives in a context, not in `App`.** Any component can call `useAuth()`. Only `AuthProvider` decides what an error from `/auth/me` means: a 401 clears the token, anything else (such as the API being down) does not (D5).
- **Routing instead of page-swapping state.** Every screen has a URL, and Back, refresh and bookmarks work. The "must be logged in" rule lives in one place (`RequireAuth`), not in each page.
- **The shell is a layout route.** `AppShell` renders the sidebar and an `<Outlet />`, and every signed-in page appears inside it. Public pages sit outside it, so login never shows the sidebar.
- **Small screens use a drawer built on the native `<dialog>` element.** Below 860px the persistent sidebar is hidden and a top bar with a menu button opens the same `Sidebar` inside a modal `<dialog>`. The browser provides the focus trap, Escape to close, the dimmed backdrop and returning focus to the menu button, so we write far less accessibility code. The trade-off is that `Sidebar` renders twice (one copy visible at a time), and the app keeps its own `drawerOpen` state in step with the dialog (D22).
- **`nav.ts` drives both the sidebar and the routes.** A new page is one line in one place. The trade-off is that a page with real content needs a small exception to the generic placeholder route.

### The services layer: transactions (added in Phase 3)
- `services/transactions.py` builds the list query from one `_conditions()` function, so the page of items and the `total` always agree. Filters arrive as a `TransactionFilters` dataclass; the router validates them (reversed dates, a category together with `uncategorised`) and resolves a category filter to the category plus its subcategories.
- A category is looked up with the categories service's owner-filtered `get_category`, so another user's category is a 404 here too (D7).
- Deleting a category with transactions lives in `services/categories.py` and changes both tables in the caller's single transaction (D31).

### How a data page is built (CategoriesPage is the pattern)
- The **page owns the data**: it loads from `api.ts`, holds the list in state, and exposes `create`, `update`, `archive` and `reorder` handlers that call the API and then update that state. Child components receive data and callbacks through props and never call `fetch`.
- Loading uses an effect with a `cancelled` flag, so a stale response (React StrictMode runs effects twice in development) can't overwrite newer state. A page-level status (`loading`, `error`, `ready`) drives what is shown, and a failed load has a Try again button.
- Mutations wait for the server's answer, then update local state with the returned object. Nothing is shown as saved until it is.
- Display preferences (which sections are open) go through `useLocalStorageState` (D12).
- The page owns `editing` (which category's dialog is open), the search text and the drag handlers. After archive, restore, edit and reorder it reloads the list, because one action can change several rows.
- Filtering and search are client-side in `buildTree`. Search forces sections and parents open and turns reordering off.
- Drag state lives in `CategorySection`; rows only report events and show the drop line.
- Icon and colour keys from the API are drawn by `CategoryIcon`: the key picks an SVG path and a `data-colour` attribute that CSS maps to a colour (D25).

### Styling
- **Design tokens in `index.css`**: every colour, radius and shadow is a CSS variable, with the dark values under `[data-theme="dark"]`. Components read tokens and never hard-code colours, so a theme or brand change is edited once (D10).
- **Plain CSS beside each component** (`Sidebar.tsx` and `Sidebar.css`). No CSS framework: it keeps the project small, and learning the underlying CSS is part of the goal. The cost is more hand-written CSS, which the tokens keep consistent.
- The theme is applied through `<html data-theme>`. `ThemeProvider` follows the device ("System") until the user chooses.

### How auth and routing fit together
`main.tsx` nests `ThemeProvider`, then `BrowserRouter`, then `AuthProvider`, then `App`. On load, `AuthProvider` sets `loading` if a token exists and asks `/auth/me`. While loading, the guards render nothing, so you never see the login page flash. Then `RequireAuth` lets authenticated users through to the shell; `PublicOnly` bounces them away from `/login`.

### Lists that grow: filters in the URL and Load more (TransactionsPage is the pattern)
- The filters are the source of truth in the URL (`useSearchParams`). The page derives a `filterKey` from them; when it changes, an effect loads the first page.
- Loading and error states are **derived** by comparing a request key (retry count plus filters) with the key of the data on screen, so no effect has to set state before it starts. This also keeps the React Compiler lint rules quiet.
- "Load more" appends the next page, ignores a response that arrives after the filters changed, and skips ids it already has.
- The search box keeps its own text and updates the URL 300 ms after typing stops.
- Amounts are formatted only through `formatRand`, and the sign decides the colour and the +/− mark (never colour alone).

### The Payment Planner (added in Phase 4)
- **A plan stores its rule, not its dates (D32).** Only paid and skipped payments are rows (`plan_payments`). Upcoming, overdue and calendar items are computed from the rule and "today" (Africa/Johannesburg, a fixed UTC+2). `get_today` is a dependency, so tests can fix the date. The trade-off is recomputing on each view, in return for nothing to keep in sync when a plan is edited.
- **One plans table, loan data beside it (D33).** `payment_plans` holds bills, loans and investment contributions (`plan_type`). Loan-only data is in `debt_terms` and `debt_rate_changes`.
- **A Timeline hides the difference (D34).** The service builds a `Timeline` (end date, the amount for each due date, schedule rows). Bills are flat; loans take both from the amortisation schedule. Upcoming, calendar, pay defaults and stats all read it, so none of them care about the plan type.
- **Loan maths is pure (D35).** `amortisation.py` has no database and no clock, uses `Decimal`, monthly compounding and rates in basis points, and is tested against known figures.
- **Projections are read-only (D38 to D40).** They live under `/payment-plans/{id}/projections/` (extra payment, rate, price), rebuild the schedule with a change applied, and save nothing.
- **Route order matters.** Fixed paths (`/upcoming`, `/calendar`, `/debt-preview`, `/debts`) are declared before `/{plan_id}`, so FastAPI doesn't read them as an id.
- **Frontend:** `PaymentPlannerPage` owns the data and a `version` counter that the calendar and schedule watch, so one `refresh()` reloads everything. Dialogs use the native `<dialog>`. What-if panels fetch after a short pause and show a result only if its request key still matches the inputs, so a late answer can't overwrite a newer one.

## Where does new code go? (a feature checklist)
**Backend**
1. Model in `models/` and import it in `migrations/env.py` and `tests/conftest.py`.
2. `alembic revision --autogenerate`, read the migration, then upgrade.
3. Schemas in `schemas/`.
4. Tests first, including cross-user tests.
5. Owner-scoped functions in `services/`, then the router in `routers/`, mounted in `main.py`.

**Frontend**
1. API functions and types in `api.ts`.
2. The page in `pages/`; reusable parts in `components/`.
3. Add the route (or the `nav.ts` entry), and use only tokens for colour.

**Docs**
Update `PLAN.md` for status, `DECISIONS.md` if a choice was made, and this file if the structure changed.

## Known limitations (on purpose, for now)
- Payment Planner: no per-plan payment history, a paid payment can't be undone or edited, and investment contributions have no growth projection.
- Planned bills are not yet counted in any budget or total (Phase 5 and 6 decide how).
- The Transactions list has no totals, no sorting choices and no export yet (Phase 6). Filters are not remembered once you leave the page.
- Day labels ("Today") are computed when the list loads, so they go stale if the page is left open past midnight.
- Category reordering by drag works with a mouse only: no touch or keyboard route yet (D28).
- The token lives in `localStorage` and there are no refresh tokens (D5). Hardening, Phase 7.
- Pressing Escape while the account menu is open inside the mobile drawer closes both the menu and the drawer.
- No global handling of a token that expires mid-session. Pages now make data requests, so an expired token shows an error on the Categories page instead of redirecting to login. Fix in Phase 7, or sooner if it annoys.
