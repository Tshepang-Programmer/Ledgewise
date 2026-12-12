# backend/app/routers/categories.py
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models.category import Category
from app.models.user import User
from app.schemas.category import (
    CategoryCreate,
    CategoryImpact,
    CategoryOrder,
    CategoryRead,
    CategoryUpdate,
)
from app.services import categories as category_service

router = APIRouter(prefix="/categories", tags=["categories"])

DUPLICATE_DETAIL = "A category with that name already exists in this section"


def get_owned_category(db: Session, user: User, category_id: int) -> Category:
    """The category if it is the user's own; otherwise 404 (D7)."""
    category = category_service.get_category(db, user.id, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


@router.get("", response_model=list[CategoryRead])
def list_categories(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[Category]:
    return category_service.list_categories(db, current_user.id)


@router.post("", response_model=CategoryRead, status_code=201)
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Category:
    try:
        category = category_service.create_category(db, current_user.id, payload)
    except category_service.ParentNotFoundError:
        raise HTTPException(
            status_code=404, detail="Parent category not found"
        ) from None
    except category_service.CategoryConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.detail) from None
    except category_service.DuplicateCategoryError:
        raise HTTPException(status_code=409, detail=DUPLICATE_DETAIL) from None

    db.commit()
    db.refresh(category)
    return category


@router.put("/order", response_model=list[CategoryRead])
def reorder_categories(
    payload: CategoryOrder,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Category]:
    try:
        ordered = category_service.reorder_categories(db, current_user.id, payload.ids)
    except category_service.CategoryNotFoundError:
        raise HTTPException(status_code=404, detail="Category not found") from None
    except category_service.CategoryConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.detail) from None

    db.commit()
    for category in ordered:
        db.refresh(category)
    return ordered


@router.patch("/{category_id}", response_model=CategoryRead)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Category:
    category = get_owned_category(db, current_user, category_id)

    try:
        category_service.update_category(db, category, payload)
    except category_service.ParentNotFoundError:
        raise HTTPException(
            status_code=404, detail="Parent category not found"
        ) from None
    except category_service.CategoryConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.detail) from None
    except category_service.DuplicateCategoryError:
        raise HTTPException(status_code=409, detail=DUPLICATE_DETAIL) from None

    db.commit()
    db.refresh(category)
    return category


@router.post("/{category_id}/archive", response_model=CategoryRead)
def archive_category(
    category_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Category:
    category = get_owned_category(db, current_user, category_id)
    category_service.archive_category(db, category)
    db.commit()
    db.refresh(category)
    return category


@router.post("/{category_id}/restore", response_model=CategoryRead)
def restore_category(
    category_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Category:
    category = get_owned_category(db, current_user, category_id)
    try:
        category_service.restore_category(db, category)
    except category_service.CategoryConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.detail) from None

    db.commit()
    db.refresh(category)
    return category


@router.get("/{category_id}/impact", response_model=CategoryImpact)
def category_impact(
    category_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, int]:
    category = get_owned_category(db, current_user, category_id)
    return {"transaction_count": category_service.count_transactions(db, category)}


@router.delete("/{category_id}", status_code=204)
def delete_category(
    category_id: int,
    transactions: Literal["keep", "delete"] | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    category = get_owned_category(db, current_user, category_id)
    try:
        category_service.delete_category(db, category, transactions)
    except category_service.CategoryConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.detail) from None

    db.commit()
