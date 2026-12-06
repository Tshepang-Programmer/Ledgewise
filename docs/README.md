# Ledgewise

A personal budgeting and expense web app for South African rand (ZAR). Built as a learning project, with workspaces and enterprise finance planned for later phases.

**Status:** Phase 1 (auth) is done. Phase 2 (categories) is in progress. See [docs/PLAN.md](docs/PLAN.md).

## Stack
- Backend: FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, PostgreSQL
- Frontend: React + TypeScript (Vite)
- Auth: JWT, Argon2 password hashing
- Hosting: Azure (planned, Phase 8)

## Layout
```
backend/    FastAPI app, Alembic migrations, pytest tests
frontend/   React + TypeScript app
docs/       PLAN.md, DESIGN.md, DECISIONS.md, specs/
CLAUDE.md   instructions for Claude Code
```

## First-time setup (Windows, PowerShell)

**1. Database.** In `psql` as a superuser:
```sql
CREATE USER ledgewise_user WITH PASSWORD '<choose a password>';
CREATE DATABASE ledgewise OWNER ledgewise_user;
CREATE DATABASE ledgewise_test OWNER ledgewise_user;
```

**2. Backend configuration.** Copy `backend/.env.example` to `backend/.env` and fill in:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | The development database (`ledgewise`) |
| `TEST_DATABASE_URL` | The test database (`ledgewise_test`) |
| `JWT_SECRET` | Signing key. Use a long random value, never a word. |

Generate a secret with:
```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

**3. Backend dependencies and schema.**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
```

**4. Frontend dependencies.**
```powershell
cd frontend
npm install
```

## Run
```powershell
cd backend;  uvicorn app.main:app --reload     # http://127.0.0.1:8000  (docs at /docs)
cd frontend; npm run dev                        # http://localhost:5173
```

## Test and lint
```powershell
cd backend
pytest -v
ruff check .
ruff format .
```
Run these from `backend/`. Tests use `ledgewise_test`, so they never touch development data.

## Database migrations
```powershell
cd backend
alembic revision --autogenerate -m "describe the change"
# Open the new file in migrations/versions and read it before continuing
alembic upgrade head
```
Every new model must be imported in `migrations/env.py` and `tests/conftest.py`.

## Contributing workflow
One branch per feature (`feature/<name>`), small imperative commits, merge to `main` when the feature's tests pass. See [CLAUDE.md](CLAUDE.md) for the conventions.
