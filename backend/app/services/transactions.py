# backend/app/services/transactions.py
from dataclasses import dataclass
from datetime import date
from typing import Literal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.transaction import Transaction
from app.schemas.transaction import TransactionCreate, TransactionUpdate
from app.services.categories import get_category


class CategoryNotFoundError(Exception):
    """The category doesn't exist, or isn't the user's own."""


class CategoryArchivedError(Exception):
    """New transactions can't use an archived category."""


def get_transaction(
    db: Session, user_id: int, transaction_id: int
) -> Transaction | None:
    """The one place a single transaction is looked up: always filtered by owner."""
    return db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.user_id == user_id
        )
    )


@dataclass(frozen=True)
class TransactionFilters:
    """What the list should be narrowed to. Every field is optional."""

    date_from: date | None = None
    date_to: date | None = None
    # Already resolved to the category and its subcategories (see below).
    category_ids: list[int] | None = None
    uncategorised: bool = False
    direction: Literal["in", "out"] | None = None
    search: str | None = None


def category_filter_ids(db: Session, user_id: int, category_id: int) -> list[int]:
    """The category plus its subcategories, so filtering by "Food" also finds
    transactions filed under "Food > Groceries". Owner-checked like any lookup."""
    category = get_category(db, user_id, category_id)
    if category is None:
        raise CategoryNotFoundError
    child_ids = db.scalars(
        select(Category.id).where(
            Category.parent_id == category.id, Category.user_id == user_id
        )
    )
    return [category.id, *child_ids]


def _escape_like(text: str) -> str:
    # In a LIKE pattern, % and _ are wildcards. A search for "50%" means the
    # literal text, so they are escaped (with a backslash, declared below).
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _conditions(user_id: int, filters: TransactionFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [Transaction.user_id == user_id]
    if filters.date_from is not None:
        conditions.append(Transaction.occurred_on >= filters.date_from)
    if filters.date_to is not None:
        conditions.append(Transaction.occurred_on <= filters.date_to)
    if filters.category_ids is not None:
        conditions.append(Transaction.category_id.in_(filters.category_ids))
    if filters.uncategorised:
        conditions.append(Transaction.category_id.is_(None))
    if filters.direction == "in":
        conditions.append(Transaction.amount_cents > 0)
    elif filters.direction == "out":
        conditions.append(Transaction.amount_cents < 0)
    if filters.search:
        pattern = f"%{_escape_like(filters.search)}%"
        conditions.append(Transaction.description.ilike(pattern, escape="\\"))
    return conditions


def list_transactions(
    db: Session,
    user_id: int,
    filters: TransactionFilters,
    limit: int,
    offset: int,
) -> tuple[list[Transaction], int]:
    """One page of matching transactions (newest first) and the total match count."""
    conditions = _conditions(user_id, filters)
    total = db.scalar(select(func.count()).select_from(Transaction).where(*conditions))
    items = db.scalars(
        select(Transaction)
        .where(*conditions)
        # id breaks ties so the order, and therefore paging, is stable.
        .order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(items), total or 0


def _check_category_usable(db: Session, user_id: int, category_id: int) -> None:
    # Same owner-filtered lookup as everywhere else (D7): another user's
    # category looks exactly like one that doesn't exist.
    category = get_category(db, user_id, category_id)
    if category is None:
        raise CategoryNotFoundError
    if category.is_archived:
        raise CategoryArchivedError


def create_transaction(
    db: Session, user_id: int, payload: TransactionCreate
) -> Transaction:
    if payload.category_id is not None:
        _check_category_usable(db, user_id, payload.category_id)

    transaction = Transaction(
        user_id=user_id,
        category_id=payload.category_id,
        amount_cents=payload.amount_cents,
        occurred_on=payload.occurred_on,
        description=payload.description,
    )
    db.add(transaction)
    db.flush()
    return transaction


def update_transaction(
    db: Session, transaction: Transaction, payload: TransactionUpdate
) -> Transaction:
    sent = payload.model_fields_set

    # Only a real change of category is checked. Fixing the description of a
    # transaction whose category has since been archived must still work.
    if "category_id" in sent and payload.category_id != transaction.category_id:
        if payload.category_id is not None:
            _check_category_usable(db, transaction.user_id, payload.category_id)
        transaction.category_id = payload.category_id

    # The schema already rejects null for these three, so the `is not None`
    # checks never skip a real change. They tell the type checker the same thing.
    if payload.amount_cents is not None:
        transaction.amount_cents = payload.amount_cents
    if payload.occurred_on is not None:
        transaction.occurred_on = payload.occurred_on
    if payload.description is not None:
        transaction.description = payload.description

    db.flush()
    return transaction


def delete_transaction(db: Session, transaction: Transaction) -> None:
    db.delete(transaction)
    db.flush()
