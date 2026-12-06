# Ledgewise: project brief

Short orientation for chats in the Ledgewise Claude Project. The detail lives in the repo: `docs/PLAN.md` (roadmap and status), `docs/DESIGN.md`, `docs/DECISIONS.md`, `docs/specs/`, and `CLAUDE.md` (conventions). Last reviewed 2026-12-06.

## What it is
A personal budgeting and expense web app for South African rand (ZAR). Version 1 is for personal use. Workspaces and enterprise finance come later (Phases 9 to 11), so don't make multi-user or multi-organisation support harder to add.

## Stack
FastAPI, SQLAlchemy 2.x (sync), Alembic, Pydantic v2, PostgreSQL; React + TypeScript (Vite); JWT auth with Argon2 hashing; Azure deployment later (the owner holds AZ-900, no hands-on yet); Git and GitHub, one branch per feature.

## Where we are
Phases 0 and 1 (foundation, auth) are done. Phase 2 (categories) is in progress. Ownership is `user_id`. See `docs/PLAN.md` for the current slice.

## About the owner
Comfortable with Python and Git. Wants to get better at SQLAlchemy and is learning FastAPI and React properly: the goal is to understand, not just get code. About 2 hours a day. Works on Windows in PowerShell.

## How to help
- Mix of modes: sometimes write the code and explain it; sometimes give an exercise, then review the attempt.
- Explain the why and name the trade-offs.
- Build in thin vertical slices (database, API, UI), with small steps and a check for each.
- Point out mistakes and weak design directly.
- Money is integer cents, never float. ZAR only.
- Follow the UI principles: clean by default, interactive, progressive disclosure, contextual actions, personalised.

## Out of scope until Phase 9
Enterprise features, tax/VAT, multiple currencies, receipts, Docker, CI.
