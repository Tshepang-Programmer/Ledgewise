# Tools: study notes

What every tool in Ledgewise is, how it works, and why we use it. Written to study from and to decode the boilerplate. Each entry has the same shape: **What**, **How**, **Why**, **In Ledgewise**, and a **Trap** where we've hit one. For how the pieces are organised, see `ARCHITECTURE.md`; for why we chose them, `DECISIONS.md`.

Contents: [The big picture](#the-big-picture) · [Backend](#backend) · [Database](#database) · [Testing and quality](#testing-and-quality) · [Frontend](#frontend) · [Workflow tools](#workflow-tools) · [Boilerplate decoded](#boilerplate-decoded) · [Glossary](#glossary) · [Cheat sheet](#cheat-sheet) · [Coming later](#coming-later) · [Self-check](#self-check-questions)

## The big picture
```
React page --fetch--> Uvicorn --> FastAPI route --> SQLAlchemy --> PostgreSQL
 (Vite serves it)                  (Pydantic checks        (Alembic created
                                    input and output)       the tables)
```
Tests (pytest) call the FastAPI app directly. Ruff keeps the Python tidy; the linter and TypeScript do the same for the frontend.

---

## Backend

### Python virtual environment (`venv`) and `pip`
- **What:** an isolated folder of installed packages for one project. `pip` installs into it.
- **How:** activating it puts its `python` and `pip` first on your PATH, so `pip install fastapi` affects only this project.
- **Why:** projects need different versions of the same package, and a clean environment makes the project reproducible.
- **In Ledgewise:** the dependency list lives in the backend folder (check the exact file name in your repo). Housekeeping item: ours currently sits outside the repo; it should be `backend/.venv`.
- **Trap:** installing into the wrong environment gives "module not found" even though pip said success. Check which `python` is active.

### FastAPI
- **What:** a Python web framework for building APIs.
- **How:** you write a function and decorate it with a route (`@router.post("/register")`). FastAPI reads the **type hints** to decide what the request must contain, validates it, calls your function, and turns the return value into JSON. It also builds interactive docs automatically at `/docs` (Swagger UI).
- **Why:** type-hint-driven validation removes a lot of hand-written checks, it's fast, and the auto docs are a built-in way to try endpoints.
- **In Ledgewise:** `app/main.py` creates the app and mounts routers; `app/routers/auth.py` holds `register`, `login`, `me`.
- **Key idea, dependency injection:** a route can declare `db: Session = Depends(get_db)` or `user: User = Depends(get_current_user)`. FastAPI runs those first and passes the results in. Routes never build their own database session or parse tokens, and tests can replace a dependency (`dependency_overrides`).
- **Status codes we use:** 200 OK, 201 Created, 204 No Content (delete), 401 not authenticated, 404 not found (also for someone else's data), 409 conflict (duplicate), 422 validation failed (FastAPI's automatic response).

### Uvicorn
- **What:** the server that actually listens on a port and runs your FastAPI app (an ASGI server).
- **How:** `uvicorn app.main:app --reload` means "import `app` from `app/main.py`"; `--reload` restarts when files change.
- **Why:** FastAPI is only the app; something has to speak HTTP to it.
- **Trap:** run it from `backend/`, or the `app.main` import path won't resolve.

### Query parameters with `Annotated`
- **What:** `limit: Annotated[int, Query(ge=1, le=200)] = 50` declares a query parameter and its validation. The older `limit: int = Query(50, ...)` puts a function call in a default value, which ruff's B008 rule flags. An `alias="from"` lets a parameter use a name that is a Python keyword.

### Pydantic v2
- **What:** a library that defines data shapes as Python classes and validates data against them.
- **How:** `class UserCreate(BaseModel): email: EmailStr; password: str`. Passing bad data raises a validation error with a clear message. `ConfigDict(from_attributes=True)` lets a schema be built from a SQLAlchemy object.
- **Why:** it is the API contract. It is separate from the database model so the API never leaks fields like `hashed_password`.
- **In Ledgewise:** `app/schemas/` holds request and response shapes; `config.py` uses Pydantic's settings support to read `.env`.
- **Trap:** v1 syntax (`class Config: orm_mode`) doesn't belong in v2.

### Environment variables and `.env`
- **What:** settings kept outside the code.
- **How:** `config.py` loads `.env` into a `Settings` object (`DATABASE_URL`, `JWT_SECRET`, `TEST_DATABASE_URL`). Code imports `settings`, never reads the file itself.
- **Why:** secrets must never be committed, and each environment (laptop, test, Azure) needs different values.
- **Trap:** `.env` is git-ignored, so keep `.env.example` current.

### Password hashing: pwdlib and Argon2
- **What:** one-way scrambling of passwords. **How:** `hash_password("x")` produces a string containing the salt and settings; `verify_password("x", hash)` checks a guess. Argon2 is deliberately slow and memory-hungry, which makes brute-forcing expensive.
- **Why:** if the database leaks, hashes are far less useful than plain passwords. Never store or log a plain password.
- **In Ledgewise:** `app/security.py`. A `DUMMY_HASH` is verified when the email doesn't exist, so login takes about the same time either way and doesn't reveal which emails are registered.

### JWT (PyJWT)
- **What:** a signed token proving who you are. **How:** after login the server creates a token holding claims (`sub` = user id, `exp` = expiry) and signs it with `JWT_SECRET` (HS256). The browser sends it back in `Authorization: Bearer <token>`; the server checks the signature and expiry, with no database lookup needed to trust it.
- **Why:** the server stays stateless and needs no session store.
- **Trap:** a JWT is **signed, not encrypted**. Anyone can read the payload, so never put secrets in it. And it can't be revoked before it expires (D5), so expiry is short (30 minutes).

### OAuth2 password flow in FastAPI
- **What:** FastAPI's helpers for "send credentials, get a token". `OAuth2PasswordRequestForm` reads the login form; `OAuth2PasswordBearer` pulls the Bearer token out of a request.
- **Why this matters:** the standard says the login form fields are called `username` and `password`, so Ledgewise sends the email as `username`. It's also why the `/docs` page gets a working "Authorize" button.

### CORS
- **What:** a browser rule that blocks a page from calling a different **origin** (scheme, host and port). `localhost:5173` (the frontend) and `127.0.0.1:8000` (the API) are different origins.
- **How:** the API replies with headers saying which origins are allowed. `main.py` allows `http://localhost:5173`.
- **Trap:** it's enforced by browsers only, not by tools like curl. A CORS error in the console usually means the API wasn't reachable or the origin isn't allowed.

---

## Database

### PostgreSQL and `psql`
- **What:** the relational database that stores everything. `psql` is its command-line client.
- **How:** data lives in tables with typed columns. **Constraints** enforce rules in the database itself: primary keys, `UNIQUE`, `NOT NULL`, foreign keys (`ON DELETE CASCADE` removes child rows with their parent), **indexes** (fast lookups; a unique index also enforces uniqueness, including case-insensitive ones such as `lower(name)`, and partial ones with a `WHERE`).
- **Why:** the database is the last line of defence. API checks give friendly errors, but only a constraint stops two simultaneous requests from both inserting the same email.
- **Handy `psql`:** `\l` list databases, `\dt` list tables, `\d users` describe a table, `\du` list roles.
- **Ledgewise databases:** `ledgewise` (development), `ledgewise_test` (tests).

### SQLAlchemy 2.x
- **What:** a Python toolkit that maps tables to classes (an **ORM**) and builds SQL for you.
- **How, in pieces:**
  - **Engine:** the connection pool to the database.
  - **Session:** one unit of work. You `add` objects, then `commit` writes them in one transaction (or `rollback` undoes). `refresh` reloads an object from the database.
  - **Models:** classes with `Mapped[...]` type hints and `mapped_column(...)`, all inheriting from one `Base`.
  - **Queries:** `select(User).where(User.email == email)`, run with `session.scalars(...).first()` or `.all()`.
  - **`IntegrityError`:** raised when a constraint fails (for example a duplicate); catch it, roll back, and return a 409.
- **Why:** type-checked models and queries, one language for the whole app, and the metadata is what Alembic reads.
- **In Ledgewise:** `app/db.py` (engine, session factory, `Base`, `get_db`), `app/models/`. A **naming convention** on `Base` gives every constraint a predictable name, which keeps migrations clean.
- **`default` vs `server_default`:** `default=` runs in Python when you insert; `server_default=` is set inside the database. We use `server_default=func.now()` for `created_at` so the database stamps the time.
- **Trap we hit:** `default=datetime.now()` (with brackets) runs **once at import**, giving every row the same timestamp. Pass the function (`default=datetime.now`) or, better, use `server_default`.

### SQL used in Phase 3 (SQLAlchemy)
- `select(func.count()).select_from(Model).where(...)` counts rows; the total and the page share one list of conditions.
- `.order_by(date.desc(), id.desc()).limit(n).offset(m)` pages stably, because the id breaks ties.
- `column.ilike(pattern, escape="\\")` is a case-insensitive LIKE; `%` and `_` in user text must be escaped or they act as wildcards.
- `update(Model).where(...).values(...)` and `delete(Model).where(...)` change many rows in one statement. Always filter by the owner too.

### Alembic
- **What:** version control for the database schema. Each change is a **migration** file in `migrations/versions/`.
- **How:** `alembic revision --autogenerate -m "msg"` compares your models (`Base.metadata`) with the real database and writes a migration with `upgrade()` and `downgrade()`. `alembic upgrade head` applies pending ones; the `alembic_version` table records where the database is. Other commands: `downgrade -1`, `current`, `heads`.
- **Why:** the database can be rebuilt anywhere by replaying the history, and nobody edits tables by hand.
- **Rules we follow:**
  1. Import every model in `migrations/env.py`, or autogenerate won't see it.
  2. **Read the migration before applying it.**
  3. Autogenerate can miss expression indexes and can't detect a rename (it sees a drop and an add).
- **Trap we hit:** applying a migration with the wrong columns. The fix was `downgrade -1`, deleting the file and regenerating.

---

## Testing and quality

### pytest
- **What:** the test runner. **How:** it finds `test_*.py` files and functions named `test_*`, and a plain `assert` is the check. **Fixtures** (`@pytest.fixture`) build things tests need; those in `conftest.py` are shared automatically. `pytest -v` is verbose, `-k name` runs matching tests, `-x` stops at the first failure.
- **Why:** tests prove behaviour and protect against breaking old features. For us the most important test is the **cross-user** one: user A can never see or change user B's data.
- **In Ledgewise:** `tests/conftest.py` builds tables in `ledgewise_test` from `Base.metadata` (so every model must be imported there), gives each test a clean session, and replaces `get_db` with it via `dependency_overrides`.
- **`TestClient`:** FastAPI's helper that calls your app in-process like a browser would, with no real server. It uses `httpx` under the hood, which is why that package appears in the dependencies.
- **`pytest.ini`:** sets `pythonpath` and `testpaths` so imports like `from app...` work.

### Ruff
- **What:** a very fast Python linter and formatter. **How:** `ruff check .` reports problems (unused imports, unsorted imports, likely bugs); `ruff check --fix` repairs the safe ones; `ruff format .` formats code.
- **Why:** consistent code, and it catches mistakes before runtime. Rules live in `backend/ruff.toml`.
- **Rules you've met:** `I001` unsorted imports; `B904` use `raise ... from exc` inside `except`; `B008` flags `Depends(...)` in defaults, a false positive for FastAPI, so `ruff.toml` handles it.

---

## Frontend

### Node and npm
- **What:** Node runs JavaScript outside the browser; npm installs packages (`package.json` lists them, `node_modules/` holds them, never committed). **Why:** all the frontend tooling runs on it. Common commands: `npm install`, `npm run dev`, `npm run build`, `npm run lint`.

### Vite
- **What:** the dev server and build tool. **How:** `npm run dev` serves the app with **hot module replacement** (edits appear instantly without losing state); `npm run build` makes the optimised files in `dist/` for deployment. Variables prefixed `VITE_` (like `VITE_API_URL`) are exposed to the code through `import.meta.env`.
- **Why:** instant feedback while developing, and a standard production build.

### React
- **What:** a library for building the UI from **components**: functions that return markup (JSX).
- **How, the ideas to know:**
  - **Props** are inputs to a component; **state** (`useState`) is memory inside it. Changing state re-renders it.
  - **`useEffect`** runs side effects (like fetching) after render; the function it returns is the **cleanup**, which runs before the next effect or when the component unmounts.
  - **Context** shares a value with the whole tree without passing props down (we use it for auth).
  - **Custom hooks** (`useAuth`, `useFormSubmit`) package reusable behaviour.
  - **Keys** identify list items. **Controlled inputs** keep the field's value in state.
  - **`StrictMode`** runs effects twice in development to expose bugs, which is why we write cleanup functions.
- **Why:** the screen is a function of state, so the UI stays in sync with data.

### TypeScript
- **What:** JavaScript with types, checked **before** the code runs. **How:** `type User = {...}`, generics like `request<User>(...)`, and the compiler (`npm run build`) refuses mismatches.
- **Why:** catches typos and wrong data shapes early.
- **Limit:** types disappear at runtime. A response typed as `User` is **trusted, not verified**, so the backend contract is what makes it true.

### React Router
- **What:** gives each screen a URL. **Pieces:** `BrowserRouter` (turns on routing), `Routes` and `Route` (map paths to elements), **layout routes** with `<Outlet />` (a parent that wraps children, like `AppShell`), `NavLink` (a link that knows if it's active), `Navigate` (a redirect), `useNavigate` (redirect from code).
- **Why:** Back, refresh and bookmarks work, and the login guard lives in one place.

### `useSearchParams` (React Router)
- **What:** a `useState`-like hook whose state is the URL's query string (`?q=wool&from=2026-12-01`). Use `setSearchParams(fn, { replace: true })` to change it without adding a history entry for every keystroke.
- **In Ledgewise:** the Transactions filters, so refresh, Back and bookmarks keep them.

### `Intl.NumberFormat` and `toLocaleDateString`
- **What:** the browser's built-in locale formatting. `new Intl.NumberFormat("en-ZA", { style: "currency", currency: "ZAR" })` gives "R 1 250,50". **Rule:** only for display; money is converted with integer arithmetic (`money.ts`), never floats.
- **Trap:** `date.toISOString()` is the UTC date, which is the wrong day for part of every evening in South Africa. Build "YYYY-MM-DD" from the local parts instead.

### CSS variables (design tokens) and plain CSS
- **What:** values like `--color-primary` defined once in `index.css` and used as `var(--color-primary)`. Dark mode redefines them under `[data-theme="dark"]`, so every component recolours with no extra code.
- **Why:** consistency and easy theming. No CSS framework, so you learn the real thing; the tokens keep it tidy.

### `localStorage` and `fetch`
- **`fetch`:** the browser's built-in way to make HTTP requests; `api.ts` wraps it once in `request()`. **`localStorage`:** a small string key-value store in the browser that survives reloads; it holds the token and the theme.
- **Trap:** scripts on the page can read it (XSS), so the token move to an httpOnly cookie is planned (D5).

### The native `<dialog>` element
- **What:** a built-in browser element for dialogs and drawers. **How:** `dialog.showModal()` opens it as a **modal**: the browser dims the page behind it (`::backdrop`), makes the rest of the page inert, traps keyboard focus inside, closes on Escape, and returns focus to the element that opened it. `dialog.close()` closes it, and a `close` event fires either way.
- **Why:** that is a lot of accessibility behaviour for free. **In Ledgewise:** the mobile navigation drawer in `AppShell` and the category edit dialog.
- **Trap:** the browser owns the open state, so React state has to be kept in step with it (an effect calls `showModal()` or `close()`, and the `onClose` event updates state).

### HTML drag and drop
- **What:** built-in browser events for dragging: `dragstart` and `dragend` on the dragged element, `dragover` and `drop` on targets. **Key rule:** a target only accepts a drop if its `dragover` handler calls `event.preventDefault()`. Firefox also needs `dataTransfer.setData` before a drag starts.
- **In Ledgewise:** the category drag handle (D28). **Trap:** no touch support; libraries like `@dnd-kit` fill that gap.

### Fontsource (Inter)
- **What:** npm packages that bundle fonts. **Why:** self-hosting means no third-party request and no layout shift.

---

## Workflow tools

### Git and GitHub
- **What:** Git records history locally; GitHub hosts a shared copy. **How:** work on a `feature/...` branch, make small commits, merge into `main`. Our remote is called `Laptop`, not `origin`.
- **Why:** you can undo mistakes, try ideas safely and see how the project grew.
- **`.gitignore`** keeps `.env`, `node_modules/` and `.venv` out of the repo.

### VS Code and PowerShell
- **What:** your editor and terminal. **Trap:** the editor's auto-import once chose a wrong path (`from Ledgewise.backend.app...`); imports here start at `app`.

### Swagger UI (`/docs`)
- **What:** the interactive API page FastAPI builds for you at `http://127.0.0.1:8000/docs`. **Why:** try an endpoint without writing a client, and see the exact request and response shapes.

---

## Boilerplate decoded
Simplified versions of the patterns you'll keep seeing.

**1. `get_db`: one session per request**
```python
def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db        # the route runs here, using db
    finally:
        db.close()      # always runs, even if the route raised
```
`yield` makes it a dependency with cleanup. FastAPI runs everything before `yield` first, hands over `db`, and runs the `finally` after the response.

**2. `get_current_user`: a token becomes a user**
```python
def get_current_user(token = Depends(oauth2_scheme), db = Depends(get_db)) -> User:
    # 1. decode and verify the JWT (signature and expiry)
    # 2. read the user id from "sub"
    # 3. load that user; if anything fails, raise the same 401
    return user
```
Any route that lists `Depends(get_current_user)` is protected, and it receives the user.

**3. A model**
```python
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
```
`Mapped[int]` is the Python type; `mapped_column(...)` is the column's database behaviour.

**4. `migrations/env.py`: why the odd imports**
It sets `target_metadata = Base.metadata`. A model only registers itself on `Base.metadata` when its file is **imported**, so `env.py` imports every model (with `# noqa: F401`, because Ruff would call them unused). Same reason in `conftest.py`.

**5. `conftest.py`: a clean database for each test**
The usual pattern: create the tables in `ledgewise_test`, give each test a session that starts clean, and swap `get_db` for it with `app.dependency_overrides[get_db] = ...`. Open your own `conftest.py` and match each step to a line.

**6. `api.ts` `request<T>()`**
Adds the `Authorization` header from `localStorage`, calls `fetch`, turns any non-OK response into an `ApiError(status, message)`, returns `json()` typed as `T` (and `undefined` for 204).

**7. `main.tsx`: the nesting order**
`ThemeProvider` > `BrowserRouter` > `AuthProvider` > `App`. Each provider needs the one above it: `AuthProvider` can use routing, and everything can read the theme.

---

## Glossary
| Term | Meaning |
|---|---|
| ORM | Object-relational mapper: tables as Python classes (SQLAlchemy) |
| Migration | A versioned schema change file (Alembic) |
| Fixture | A reusable test setup piece (pytest) |
| Dependency injection | The framework supplies what a function needs (FastAPI `Depends`) |
| Schema (Pydantic) | A data shape for requests and responses, not a database schema |
| Origin | Scheme plus host plus port; the unit CORS compares |
| JWT claim | A field inside the token (`sub`, `exp`) |
| Bearer token | A token sent as `Authorization: Bearer ...` |
| Idempotent | Safe to run twice with the same result (the default-category provisioning must be) |
| HMR | Hot module replacement: Vite updates the page without a full reload |
| Unmount | A component leaving the screen; its effect cleanup runs |
| Layout route | A parent route that renders shared UI and an `<Outlet />` |
| Design token | A named style value (a CSS variable) |

## Cheat sheet
| Task | Command (from the folder shown) |
|---|---|
| Run the API | `backend`: `uvicorn app.main:app --reload` |
| Run the tests | `backend`: `pytest -v` |
| Lint and format Python | `backend`: `ruff check .` then `ruff format .` |
| New migration | `backend`: `alembic revision --autogenerate -m "msg"` |
| Apply migrations | `backend`: `alembic upgrade head` |
| Undo the last migration | `backend`: `alembic downgrade -1` |
| Where is the database? | `backend`: `alembic current` |
| Run the frontend | `frontend`: `npm run dev` |
| Check the frontend | `frontend`: `npm run lint` then `npm run build` |
| Try the API | open `http://127.0.0.1:8000/docs` |
| Inspect a table | `psql`: `\d tablename` |

## Coming later
- **Docker:** packages the app and its dependencies into an image that runs the same everywhere (Phase 8 decision).
- **GitHub Actions (CI):** runs tests and lint on every push.
- **Azure:** Azure Database for PostgreSQL (managed database), App Service or Container Apps (run the API), Static Web Apps (host the frontend), Key Vault (secrets). Phase 8.
- **Charts library:** for analytics (Phase 6), chosen then.
- Add each new tool to this file when it's introduced.

## Self-check questions
1. Why do we keep SQLAlchemy models and Pydantic schemas separate?
2. What does `Depends(get_current_user)` do, and why is ownership never read from the request body?
3. Why is the uniqueness rule in the database as well as in the API?
4. What is the difference between `default` and `server_default`?
5. Why must a new model be imported in both `env.py` and `conftest.py`?
6. What can and can't a JWT protect? Why is the payload not secret?
7. Why does the login form call the email field `username`?
8. What does an effect's cleanup function prevent, and why does `StrictMode` help find those bugs?
9. Why does `AuthProvider` clear the token only on a 401?
10. Why is a CORS error not a server bug in the usual sense?
