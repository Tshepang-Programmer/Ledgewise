from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models.category import Category
from app.models.user import User
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from app.services import categories as category_service

router = APIRouter(prefix="/categories", tags=["categories"])

DUPLICATE_DETAIL = "A category with that name already exists in this section"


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
    except category_service.DuplicateCategoryError:
        raise HTTPException(status_code=409, detail=DUPLICATE_DETAIL) from None

    db.commit()
    db.refresh(category)
    return category


@router.patch("/{category_id}", response_model=CategoryRead)
def rename_category(
    category_id: int,
    payload: CategoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Category:
    category = category_service.get_category(db, current_user.id, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")

    try:
        category_service.rename_category(db, category, payload)
    except category_service.DuplicateCategoryError:
        raise HTTPException(status_code=409, detail=DUPLICATE_DETAIL) from None

    db.commit()
    db.refresh(category)
    return category
