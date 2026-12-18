# backend/app/schemas/budget.py
from typing import Literal

from pydantic import BaseModel, Field

from app.models.category import Classification
from app.schemas.transaction import MAX_AMOUNT_CENTS


class BudgetCreate(BaseModel):
    category_id: int
    amount_cents: int = Field(gt=0, le=MAX_AMOUNT_CENTS)


class BudgetUpdate(BaseModel):
    amount_cents: int = Field(gt=0, le=MAX_AMOUNT_CENTS)


class BudgetRead(BaseModel):
    """One budget as it stands in one month."""

    id: int
    category_id: int
    category_name: str
    parent_name: str | None
    classification: Classification
    icon: str
    colour: str
    category_archived: bool
    amount_cents: int
    spent_cents: int
    planned_cents: int
    overdue_cents: int
    remaining_cents: int
    spent_percent: int
    committed_percent: int
    status: Literal["ok", "near", "over"]


class BudgetTotals(BaseModel):
    amount_cents: int
    spent_cents: int
    planned_cents: int
    remaining_cents: int


class BudgetMonth(BaseModel):
    month: str  # "2026-12"
    items: list[BudgetRead]
    totals: BudgetTotals