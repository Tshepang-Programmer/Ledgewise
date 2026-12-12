# backend/app/routers/transactions.py
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.transaction import (
    TransactionCreate,
    TransactionPage,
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


@router.get("", response_model=TransactionPage)
def list_transactions(
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    category_id: int | None = None,
    uncategorised: bool = False,
    direction: Literal["in", "out"] | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, object]:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=422, detail="The from date must be on or before the to date"
        )
    if category_id is not None and uncategorised:
        raise HTTPException(
            status_code=422, detail="Choose a category or uncategorised, not both"
        )

    category_ids = None
    if category_id is not None:
        try:
            category_ids = transaction_service.category_filter_ids(
                db, current_user.id, category_id
            )
        except transaction_service.CategoryNotFoundError:
            raise HTTPException(status_code=404, detail="Category not found") from None

    filters = transaction_service.TransactionFilters(
        date_from=date_from,
        date_to=date_to,
        category_ids=category_ids,
        uncategorised=uncategorised,
        direction=direction,
        search=q.strip() if q and q.strip() else None,
    )
    items, total = transaction_service.list_transactions(
        db, current_user.id, filters, limit, offset
    )
    return {"items": items, "total": total}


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
