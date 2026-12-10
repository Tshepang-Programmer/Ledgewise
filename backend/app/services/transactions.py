# backend/app/services/transactions.py
from sqlalchemy import select
from sqlalchemy.orm import Session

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


def list_transactions(db: Session, user_id: int) -> list[Transaction]:
    # Newest first; id breaks ties so the order is stable.
    return list(
        db.scalars(
            select(Transaction)
            .where(Transaction.user_id == user_id)
            .order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
        )
    )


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
