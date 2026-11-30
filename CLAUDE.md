# CLAUDE.md

Standing instructions for Claude Code in the Ledgewise repo.

## Project
Ledgewise is a personal budgeting and expense app (commercial features later). Monorepo:
- `backend/`: FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, PostgreSQL
- `frontend/`: React (Vite)

## The developer is learning
The owner is learning FastAPI and React and wants to understand every change.
- Before writing non-trivial code, briefly explain the approach and why.
- When I say "exercise mode", don't write the solution: give a small task, hints, then review my attempt.
- When I say "build mode", write the code and explain it afterwards.
- Default to build mode for boilerplate and exercise mode for core logic (models, routes, hooks).
- Point out mistakes and weak design directly.

## Conventions
- Python: type hints everywhere, format with `ruff format`, lint with `ruff check`
- API: REST, plural nouns (`/transactions`), Pydantic schemas separate from SQLAlchemy models
- Money: stored as integer cents (ZAR). Never use float for money.
- Every schema change goes through an Alembic migration; never edit the DB by hand
- Secrets live in `.env` (never committed). Keep `.env.example` up to date
- Every endpoint that touches user data must be scoped to the logged-in user
- Add a pytest test for each new endpoint

## Git
- One branch per feature: `feature/<short-name>`
- Small commits with clear messages (imperative mood: "Add category model")
- Don't commit directly to `main`; don't push without asking

## Out of scope for now
Tax/VAT, multiple currencies, business/multi-organisation accounts, Docker, CI. Don't add these unless asked, but avoid design choices that make them hard later.

## Common commands
(Fill in as the project grows)
- Backend: `cd backend && uvicorn app.main:app --reload`
- Frontend: `cd frontend && npm run dev`
- Tests: `cd backend && pytest`
