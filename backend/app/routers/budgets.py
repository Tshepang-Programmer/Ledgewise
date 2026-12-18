# backend/app/routers/budgets.py
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user, get_today
from app.models.budget import Budget
from app.models.user import User
from app.schemas.budget import BudgetCreate, BudgetMonth, BudgetRead, BudgetUpdate
from app.services import budgets as budget_service

router = APIRouter(prefix="/budgets", tags=["budgets"])

# "2026-12": a four-digit year from 2000 to 2099 and a month from 01 to 12.
MonthQuery = Annotated[
    str | None, Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$", description="YYYY-MM")
]


def get_owned_budget(db: Session, user: User, budget_id: int) -> Budget:
    """The budget if it is the user's own; otherwise 404 (D7)."""
    budget = budget_service.get_budget(db, user.id, budget_id)
    if budget is None:
        raise HTTPException(status_code=404, detail="Budget not found")
    return budget


def _rule_error(exc: budget_service.BudgetRuleError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.get("", response_model=BudgetMonth)
def list_budgets(
    month: MonthQuery = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> BudgetMonth:
    first = budget_service.parse_month(month, today)
    return budget_service.month_view(db, current_user.id, today, first)


@router.post("", response_model=BudgetRead, status_code=201)
def create_budget(
    payload: BudgetCreate,
    month: MonthQuery = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> BudgetRead:
    try:
        budget = budget_service.create_budget(db, current_user.id, payload)
    except budget_service.BudgetRuleError as exc:
        raise _rule_error(exc) from None
    db.commit()
    first = budget_service.parse_month(month, today)
    return budget_service.budget_read(db, current_user.id, today, first, budget.id)


@router.patch("/{budget_id}", response_model=BudgetRead)
def update_budget(
    budget_id: int,
    payload: BudgetUpdate,
    month: MonthQuery = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> BudgetRead:
    budget = get_owned_budget(db, current_user, budget_id)
    budget_service.update_budget(db, budget, payload)
    db.commit()
    first = budget_service.parse_month(month, today)
    return budget_service.budget_read(db, current_user.id, today, first, budget.id)


@router.delete("/{budget_id}", status_code=204)
def delete_budget(
    budget_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    budget = get_owned_budget(db, current_user, budget_id)
    budget_service.delete_budget(db, budget)
    db.commit()