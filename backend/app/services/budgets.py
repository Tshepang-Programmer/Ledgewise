# backend/app/services/budgets.py
import calendar
from collections import defaultdict
from datetime import date
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.budget import Budget
from app.models.category import Category, Classification
from app.models.transaction import Transaction
from app.schemas.budget import (
    BudgetCreate,
    BudgetMonth,
    BudgetRead,
    BudgetTotals,
    BudgetUpdate,
)
from app.services import payment_plans as plan_service
from app.services.categories import get_category

# Income has no budget (D44). Debt and Investments can, because planned
# payments land there.
BUDGETABLE = (Classification.EXPENSE, Classification.DEBT, Classification.INVESTMENT)

NEAR_PERCENT = 80


class BudgetRuleError(Exception):
    """A rule was broken. The router turns this into an HTTP error with this status."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


# --- months ----------------------------------------------------------------


def parse_month(month: str | None, today: date) -> date:
    """The first day of the month asked for ("2026-12"), or of today's month."""
    if month is None:
        return today.replace(day=1)
    year, number = month.split("-")
    return date(int(year), int(number), 1)


def month_end(first: date) -> date:
    return first.replace(day=calendar.monthrange(first.year, first.month)[1])


# --- lookups and changes ---------------------------------------------------


def get_budget(db: Session, user_id: int, budget_id: int) -> Budget | None:
    """The one place a single budget is looked up: always filtered by owner (D7)."""
    return db.scalar(
        select(Budget).where(Budget.id == budget_id, Budget.user_id == user_id)
    )


def create_budget(db: Session, user_id: int, payload: BudgetCreate) -> Budget:
    category = get_category(db, user_id, payload.category_id)
    if category is None:
        raise BudgetRuleError(404, "Category not found")
    if category.is_archived:
        raise BudgetRuleError(
            409, "That category is archived. Restore it or pick another."
        )
    if category.classification not in BUDGETABLE:
        raise BudgetRuleError(422, "Income categories can't have a budget")

    existing = db.scalar(
        select(Budget.id).where(
            Budget.user_id == user_id, Budget.category_id == category.id
        )
    )
    if existing is not None:
        raise BudgetRuleError(409, "That category already has a budget. Edit it.")

    budget = Budget(
        user_id=user_id, category_id=category.id, amount_cents=payload.amount_cents
    )
    db.add(budget)
    try:
        db.flush()
    except IntegrityError:
        # Two requests at once: the unique constraint is the real guard.
        raise BudgetRuleError(409, "That category already has a budget.") from None
    return budget


def update_budget(db: Session, budget: Budget, payload: BudgetUpdate) -> Budget:
    budget.amount_cents = payload.amount_cents
    db.flush()
    return budget


def delete_budget(db: Session, budget: Budget) -> None:
    db.delete(budget)
    db.flush()


# --- the numbers for a month -----------------------------------------------


def _covered_ids(
    db: Session, user_id: int, category_ids: list[int]
) -> dict[int, set[int]]:
    """For each budgeted category: itself and its subcategories (two levels)."""
    covered: dict[int, set[int]] = {cid: {cid} for cid in category_ids}
    if not category_ids:
        return covered
    rows = db.execute(
        select(Category.id, Category.parent_id).where(
            Category.user_id == user_id, Category.parent_id.in_(category_ids)
        )
    )
    for child_id, parent_id in rows:
        if parent_id is not None:
            covered[parent_id].add(child_id)
    return covered


def _net_by_category(
    db: Session, user_id: int, first: date, last: date, category_ids: set[int]
) -> dict[int, int]:
    """Sum of transaction amounts per category in the month, in one query.

    Negative is money out (D15), so a month of spending sums below zero.
    """
    if not category_ids:
        return {}
    rows = db.execute(
        select(Transaction.category_id, func.sum(Transaction.amount_cents))
        .where(
            Transaction.user_id == user_id,
            Transaction.occurred_on >= first,
            Transaction.occurred_on <= last,
            Transaction.category_id.in_(category_ids),
        )
        .group_by(Transaction.category_id)
    )
    return {
        category_id: int(total) for category_id, total in rows if category_id is not None
    }


def _planned_by_category(
    db: Session, user_id: int, today: date, first: date, last: date
) -> tuple[dict[int, int], dict[int, int]]:
    """Unpaid, unskipped due dates in the month, per category (D45).

    Reads the planner's own calendar so the due-date rules live in one place.
    Returns (planned, overdue); overdue is the part of planned dated before today.
    """
    planned: dict[int, int] = defaultdict(int)
    overdue: dict[int, int] = defaultdict(int)
    for item in plan_service.calendar_items(db, user_id, today, first, last):
        if item.status in ("upcoming", "overdue"):
            planned[item.category_id] += item.amount_cents
            if item.status == "overdue":
                overdue[item.category_id] += item.amount_cents
    return planned, overdue


def _status(limit_cents: int, committed_cents: int) -> Literal["ok", "near", "over"]:
    if committed_cents > limit_cents:
        return "over"
    if committed_cents * 100 >= limit_cents * NEAR_PERCENT:
        return "near"
    return "ok"


def month_view(db: Session, user_id: int, today: date, first: date) -> BudgetMonth:
    """Every budget of the user with its figures for the month starting `first`."""
    last = month_end(first)
    rows = db.execute(
        select(Budget, Category)
        .join(Category, Category.id == Budget.category_id)
        .where(Budget.user_id == user_id)
        .order_by(
            Category.classification,
            Category.sort_order,
            func.lower(Category.name),
            Budget.id,
        )
    ).all()

    budgeted = [category.id for _, category in rows]
    covered = _covered_ids(db, user_id, budgeted)
    every_id: set[int] = set()
    for ids in covered.values():
        every_id |= ids

    net = _net_by_category(db, user_id, first, last, every_id)
    planned_map, overdue_map = _planned_by_category(db, user_id, today, first, last)

    parent_ids = {c.parent_id for _, c in rows if c.parent_id is not None}
    parent_names: dict[int, str] = {}
    if parent_ids:
        for parent_id, parent_name in db.execute(
            select(Category.id, Category.name).where(
                Category.user_id == user_id, Category.id.in_(parent_ids)
            )
        ):
            parent_names[parent_id] = parent_name

    items: list[BudgetRead] = []
    total_limit = total_spent = total_planned = 0
    budgeted_set = set(budgeted)
    for budget, category in rows:
        ids = covered[category.id]
        # Net money out, never below zero: refunds reduce it but can't make a
        # month "earn" budget back.
        spent = max(0, -sum(net.get(i, 0) for i in ids))
        planned = sum(planned_map.get(i, 0) for i in ids)
        overdue = sum(overdue_map.get(i, 0) for i in ids)
        limit = budget.amount_cents
        items.append(
            BudgetRead(
                id=budget.id,
                category_id=category.id,
                category_name=category.name,
                parent_name=parent_names.get(category.parent_id)
                if category.parent_id is not None
                else None,
                classification=category.classification,
                icon=category.icon,
                colour=category.colour,
                category_archived=category.is_archived,
                amount_cents=limit,
                spent_cents=spent,
                planned_cents=planned,
                overdue_cents=overdue,
                remaining_cents=limit - spent - planned,
                spent_percent=spent * 100 // limit,
                committed_percent=(spent + planned) * 100 // limit,
                status=_status(limit, spent + planned),
            )
        )
        # A subcategory budget under a budgeted parent is already inside the
        # parent's spent, so it is left out of the totals.
        if category.parent_id is None or category.parent_id not in budgeted_set:
            total_limit += limit
            total_spent += spent
            total_planned += planned

    return BudgetMonth(
        month=f"{first.year}-{first.month:02d}",
        items=items,
        totals=BudgetTotals(
            amount_cents=total_limit,
            spent_cents=total_spent,
            planned_cents=total_planned,
            remaining_cents=total_limit - total_spent - total_planned,
        ),
    )


def budget_read(
    db: Session, user_id: int, today: date, first: date, budget_id: int
) -> BudgetRead:
    """One budget's figures for a month: the same maths as the list."""
    for item in month_view(db, user_id, today, first).items:
        if item.id == budget_id:
            return item
    raise BudgetRuleError(404, "Budget not found")