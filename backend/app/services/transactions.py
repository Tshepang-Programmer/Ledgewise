from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.transaction import Transaction
from app.schemas.transaction import TransactionCreate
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


def create_transaction(
    db: Session, user_id: int, payload: TransactionCreate
) -> Transaction:
    if payload.category_id is not None:
        # Same owner-filtered lookup as everywhere else (D7): another user's
        # category looks exactly like one that doesn't exist.
        category = get_category(db, user_id, payload.category_id)
        if category is None:
            raise CategoryNotFoundError
        if category.is_archived:
            raise CategoryArchivedError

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
