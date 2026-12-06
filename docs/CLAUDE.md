# CLAUDE.md

Standing instructions for Claude Code in the Ledgewise repo. Last reviewed 2026-12-06.

## Project
Ledgewise is a personal budgeting and expense app. Enterprise features come later (Phase 9 onwards), so avoid choices that make them hard. Monorepo:
- `backend/`: FastAPI, SQLAlchemy 2.x (sync), Alembic, Pydantic v2, PostgreSQL
- `frontend/`: React + TypeScript (Vite)
- `docs/`: plan, design spec, decisions log and feature specs. Read the relevant one before starting a feature.

Where things are: `docs/PLAN.md` (roadmap and status), `docs/DESIGN.md` (UI rules), `docs/DECISIONS.md` (why we chose what we chose), `docs/specs/` (feature specs).

## The developer is learning
The owner is learning FastAPI, React and SQLAlchemy and wants to understand every change.
- Before writing non-trivial code, briefly explain the approach, the why and the trade-offs.
- "Exercise mode": don't write the solution. Give a small task, hints, and a way to check it, then review the attempt.
- "Build mode": write the code and explain it afterwards.
- Default to build mode for boilerplate and exercise mode for core logic (models, routes, hooks).
- Build in thin vertical slices (database, API, UI for one feature). Keep steps small, each with a check.
- Point out mistakes and weak design directly.

## Conventions

### Backend
- Python: type hints everywhere, format with `ruff format`, lint with `ruff check` (config in `backend/ruff.toml`).
- Run `uvicorn`, `pytest`, `ruff` and `alembic` from `backend/`. Imports are `from app.x import y`, never `from Ledgewise.backend.app...`.
- API: REST, plural nouns (`/categories`), Pydantic schemas separate from SQLAlchemy models.
- Money: integer cents (ZAR only). Never float. Transactions store a signed `amount_cents` (negative is money out). Interest rates and projections use `Decimal`, rounded to cents each period.
- Dates without a time (due dates, effective dates) use the `date` type. "Today" means Africa/Johannesburg, not UTC.
- Every schema change goes through an Alembic migration. Read the generated migration before applying it. Never edit the database by hand.
- Every new model must be imported in both `migrations/env.py` and `tests/conftest.py`, or autogenerate and the test database will silently miss its table.
- Secrets live in `.env` (never committed). Keep `.env.example` up to date.

### Ownership and security
- Every endpoint that touches user data is scoped to the logged-in user.
- The user comes only from `get_current_user`. Never read a user ID from a request body, path or query.
- Query each resource through one helper that filters by owner, not ad-hoc `user_id` checks in endpoints. This keeps the Phase 9 move to workspaces cheap.
- Someone else's resource returns 404, not 403.
- Duplicates return 409. The database unique index is the real guard; the API pre-check only gives a nicer error.
- All login failures return the same 401. Emails are lowercased before storing or comparing.

### Tests
- A pytest test for each new endpoint, written before the route where we can.
- Every user-owned resource needs cross-user tests: user A cannot read, change or delete user B's data.
- Tests use the separate `ledgewise_test` database.

### Frontend
- Follow `docs/DESIGN.md`. Use the CSS variables in `src/index.css`; never hard-code colours.
- Support Light, Dark and System themes on every screen.
- Clean by default, with details revealed on request (progressive disclosure). Actions appear where they apply.
- Build small reusable components and hooks rather than repeating markup.

## Git
- One branch per feature: `feature/<short-name>`.
- Small commits, imperative mood ("Add category model").
- Don't commit directly to `main`. Don't push without asking. The remote is named `Laptop`, not `origin`.

## Out of scope until Phase 9
Enterprise or multi-organisation features (organisations, departments, approvals), tax/VAT, multiple currencies, receipts, Docker and CI. Don't add these unless asked, but avoid choices that make them hard later.

## Planned after the personal MVP
The Payment Planner (Phase 4), budgets and savings goals (5), personal analytics (6), hardening (7), Azure deployment (8), then workspaces and enterprise finance (9 to 11). See `docs/PLAN.md`.

## Common commands (PowerShell, from the repo root)
- API: `cd backend; uvicorn app.main:app --reload`
- Frontend: `cd frontend; npm run dev` (http://localhost:5173; the API is at http://127.0.0.1:8000)
- Tests: `cd backend; pytest -v`
- Lint and format: `cd backend; ruff check .; ruff format .`
- New migration: `cd backend; alembic revision --autogenerate -m "describe change"`, read it, then `alembic upgrade head`
