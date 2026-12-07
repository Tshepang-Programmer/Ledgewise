# Architecture notes

How Ledgewise is organised, and why. Last updated 2026-12-06 (after the signed-in shell). Update this file in the same branch as any change to the structure, and say why.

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
    models/          SQLAlchemy tables (user.py, later category.py, ...)
    schemas/         Pydantic request and response shapes
    routers/         HTTP endpoints, one file per resource (auth.py, ...)
  migrations/        Alembic: env.py and versions/ (one file per schema change)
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

### Planned additions (from slice 2.1)
- `app/services/<resource>.py`: owner-scoped query and business-rule functions (for example "get this user's category or 404"). Routers call these, so the ownership rule exists once per resource. It also keeps the Phase 9 move to workspaces to a few files.
- Default-category provisioning runs from the registration flow, so a new user never exists without categories.

## Frontend (`frontend/src/`)
```
main.tsx           mounts the app: providers wrap everything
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
  SubmitButton, LinkButton, ThemeSelector
hooks/             useFormSubmit, useDismiss (close a popup on an outside
                   press or Escape)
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

### Styling
- **Design tokens in `index.css`**: every colour, radius and shadow is a CSS variable, with the dark values under `[data-theme="dark"]`. Components read tokens and never hard-code colours, so a theme or brand change is edited once (D10).
- **Plain CSS beside each component** (`Sidebar.tsx` and `Sidebar.css`). No CSS framework: it keeps the project small, and learning the underlying CSS is part of the goal. The cost is more hand-written CSS, which the tokens keep consistent.
- The theme is applied through `<html data-theme>`. `ThemeProvider` follows the device ("System") until the user chooses.

### How auth and routing fit together
`main.tsx` nests `ThemeProvider`, then `BrowserRouter`, then `AuthProvider`, then `App`. On load, `AuthProvider` sets `loading` if a token exists and asks `/auth/me`. While loading, the guards render nothing, so you never see the login page flash. Then `RequireAuth` lets authenticated users through to the shell; `PublicOnly` bounces them away from `/login`.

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
- The token lives in `localStorage` and there are no refresh tokens (D5). Hardening, Phase 7.
- Pressing Escape while the account menu is open inside the mobile drawer closes both the menu and the drawer.
- No global handling of a token that expires mid-session; it will come when pages make data requests.
