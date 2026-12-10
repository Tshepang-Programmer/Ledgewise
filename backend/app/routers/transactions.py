# backend/app/routers/transactions.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.transaction import (
    TransactionCreate,
    TransactionRead,
    TransactionUpdate,
)
from app.services import transactions as transaction_service

router = APIRouter(prefix="/transactions", tags=["transactions"])


def get_owned_transaction(db: Session, user: User, transaction_id: int) -> Transaction:
    """The transaction if it is the user's own; otherwise 404 (D7)."""
    transaction = transaction_service.get_transaction(db, user.id, transaction_id)
    if transaction is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return transaction


@router.get("", response_model=list[TransactionRead])
def list_transactions(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[Transaction]:
    return transaction_service.list_transactions(db, current_user.id)


@router.post("", response_model=TransactionRead, status_code=201)
def create_transaction(
    payload: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Transaction:
    try:
        transaction = transaction_service.create_transaction(
            db, current_user.id, payload
        )
    except transaction_service.CategoryNotFoundError:
        raise HTTPException(status_code=404, detail="Category not found") from None
    except transaction_service.CategoryArchivedError:
        raise HTTPException(
            status_code=409,
            detail="That category is archived. Restore it or pick another.",
        ) from None

    db.commit()
    db.refresh(transaction)
    return transaction


def _raise_category_error(exc: Exception) -> None:
    if isinstance(exc, transaction_service.CategoryNotFoundError):
        raise HTTPException(status_code=404, detail="Category not found") from None
    raise HTTPException(
        status_code=409, detail="That category is archived. Restore it or pick another."
    ) from None


@router.get("/{transaction_id}", response_model=TransactionRead)
def read_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Transaction:
    return get_owned_transaction(db, current_user, transaction_id)


@router.patch("/{transaction_id}", response_model=TransactionRead)
def update_transaction(
    transaction_id: int,
    payload: TransactionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Transaction:
    transaction = get_owned_transaction(db, current_user, transaction_id)
    try:
        transaction_service.update_transaction(db, transaction, payload)
    except (
        transaction_service.CategoryNotFoundError,
        transaction_service.CategoryArchivedError,
    ) as exc:
        _raise_category_error(exc)

    db.commit()
    db.refresh(transaction)
    return transaction


@router.delete("/{transaction_id}", status_code=204)
def delete_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    transaction = get_owned_transaction(db, current_user, transaction_id)
    transaction_service.delete_transaction(db, transaction)
    db.commit()
