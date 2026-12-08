from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Category, Classification
from app.schemas.category import CategoryCreate, CategoryUpdate


class DuplicateCategoryError(Exception):
    """A category with this name already exists in this section."""


# (name, icon key, colour key), in display order.
DEFAULT_CATEGORIES: dict[Classification, list[tuple[str, str, str]]] = {
    Classification.INCOME: [
        ("Salary", "briefcase", "emerald"),
        ("Freelance income", "dollar", "teal"),
        ("Rental income", "home", "blue"),
        ("Business income", "briefcase", "indigo"),
        ("Dividends", "dollar", "emerald"),
        ("Interest", "dollar", "sky"),
    ],
    Classification.EXPENSE: [
        ("Housing", "home", "blue"),
        ("Groceries", "cart", "amber"),
        ("Transportation", "car", "orange"),
        ("Healthcare", "heart", "rose"),
        ("Education", "book", "violet"),
        ("Entertainment", "film", "sky"),
        ("Insurance", "shield", "teal"),
        ("Utilities", "lightning", "amber"),
    ],
    Classification.DEBT: [
        ("Credit cards", "credit-card", "rose"),
        ("Personal loans", "dollar", "orange"),
        ("Vehicle finance", "car", "indigo"),
        ("Home loans", "home", "violet"),
        ("Student loans", "book", "sky"),
    ],
    Classification.INVESTMENT: [
        ("Shares", "dollar", "emerald"),
        ("ETFs", "dollar", "teal"),
        ("Unit trusts", "briefcase", "blue"),
        ("Retirement investments", "shield", "violet"),
        ("Property investments", "home", "amber"),
        ("Cryptocurrency", "lightning", "orange"),
        ("Fixed deposits", "shield", "sky"),
    ],
}


def create_default_categories(db: Session, user_id: int) -> int:
    """Add any default categories the user doesn't have yet. Returns how many."""
    existing = {
        (category.classification, category.name.lower())
        for category in db.scalars(
            select(Category).where(
                Category.user_id == user_id, Category.parent_id.is_(None)
            )
        )
    }

    created = 0
    for classification, defaults in DEFAULT_CATEGORIES.items():
        for position, (name, icon, colour) in enumerate(defaults):
            if (classification, name.lower()) in existing:
                continue
            db.add(
                Category(
                    user_id=user_id,
                    name=name,
                    classification=classification,
                    icon=icon,
                    colour=colour,
                    is_default=True,
                    sort_order=position,
                )
            )
            created += 1

    db.flush()
    return created


def list_categories(db: Session, user_id: int) -> list[Category]:
    return list(
        db.scalars(
            select(Category)
            .where(Category.user_id == user_id)
            .order_by(
                Category.classification,
                Category.sort_order,
                func.lower(Category.name),
                Category.id,
            )
        )
    )


def get_category(db: Session, user_id: int, category_id: int) -> Category | None:
    """The one place a single category is looked up: always filtered by owner."""
    return db.scalar(
        select(Category).where(Category.id == category_id, Category.user_id == user_id)
    )


def create_category(db: Session, user_id: int, data: CategoryCreate) -> Category:
    highest = db.scalar(
        select(func.max(Category.sort_order)).where(
            Category.user_id == user_id,
            Category.classification == data.classification,
            Category.parent_id.is_(None),
        )
    )
    category = Category(
        user_id=user_id,
        name=data.name,
        classification=data.classification,
        icon=data.icon,
        colour=data.colour,
        description=data.description,
        sort_order=0 if highest is None else highest + 1,
    )
    db.add(category)
    _flush_or_raise_duplicate(db)
    return category


def rename_category(db: Session, category: Category, data: CategoryUpdate) -> Category:
    category.name = data.name
    _flush_or_raise_duplicate(db)
    return category


def _flush_or_raise_duplicate(db: Session) -> None:
    # The database's unique indexes are the real guard against duplicates.
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateCategoryError from exc
