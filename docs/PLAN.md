# Ledgewise build plan

About 2 hours a day. Each phase ends with something working and committed. Treat the timings as rough; if a phase takes longer, that's learning, not failure.

## Phase 0: Setup (1-2 days)
- Create the GitHub repo `ledgewise`, clone it, add `.gitignore` (Python + Node), README, CLAUDE.md
- Create `backend/` with a virtual environment; install `fastapi`, `uvicorn`, `sqlalchemy`, `alembic`, `psycopg`, `pydantic-settings`, `pytest`, `ruff`
- Install PostgreSQL locally and create a `ledgewise` database
- Run a "hello" FastAPI endpoint and view the auto-generated docs at `/docs`
- **Learn:** how FastAPI routing, path/query parameters, and Pydantic models work

## Phase 1: Database and first resource (1 week)
- Config via `.env` and `pydantic-settings`
- SQLAlchemy 2.x engine, session dependency (`Depends`)
- Models: `User`, `Category`, `Transaction` (amount in integer cents, type income/expense, date, note)
- Set up Alembic and create the first migration
- CRUD endpoints for categories (no auth yet)
- **Learn:** SQLAlchemy relationships, sessions, migrations, schemas vs models
- **Exercise idea:** write the `Transaction` model yourself, then compare with Claude's review

## Phase 2: Authentication (1 week)
- Registration, password hashing, login returning a JWT
- A `get_current_user` dependency; protect routes
- Scope categories and transactions to the logged-in user
- Tests for auth and for "user A cannot see user B's data"
- **Learn:** dependency injection, security basics, testing with pytest

## Phase 3: Transactions API (1 week)
- CRUD for transactions, filtering by date range, category, type
- Pagination
- Summary endpoint: totals of income and expenses per month and per category
- **Learn:** query building, aggregation with SQLAlchemy, validation

## Phase 4: React frontend (2 weeks)
- Create the Vite app; learn components, props, state, `useEffect`
- Login/register pages; store the token; protected routes (React Router)
- Transactions list, add/edit/delete forms
- Categories management
- Simple monthly summary view
- Call the API with `fetch` or `axios`; handle loading and error states
- **Learn:** React fundamentals first, then data fetching (TanStack Query is a good next step)

## Phase 5: Polish (1 week)
- CORS, error handling, input validation messages
- Charts for spending by category
- Basic styling; decide on a design direction
- Update README with setup instructions

## Phase 6: Deploy to Azure (1-2 weeks)
- Containerise with Docker (backend and frontend)
- Azure Database for PostgreSQL, App Service or Container Apps for the backend, Static Web Apps for the frontend
- Environment variables and secrets, HTTPS
- GitHub Actions for CI/CD
- **Learn:** your AZ-900 knowledge becomes hands-on here. Watch costs and use free tiers where possible

## Later
- Tax/VAT, budgets and limits, recurring transactions, CSV import, multiple currencies, business accounts and roles

## Habits
- One branch per feature, small commits, merge via pull request to `main`
- Alternate between exercise mode and build mode in Claude
- End each session with a one-line note of what's next
