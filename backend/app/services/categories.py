# backend/app/services/categories.py
from typing import Literal

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Category, Classification
from app.models.payment_plan import PaymentPlan
from app.models.transaction import Transaction  # noqa: F401
from app.schemas.category import CategoryCreate, CategoryUpdate


class DuplicateCategoryError(Exception):
    """A category with this name already exists in this section."""


class CategoryNotFoundError(Exception):
    """A category in the request doesn't exist, or isn't the user's own."""


class ParentNotFoundError(Exception):
    """The parent doesn't exist, or isn't the user's own."""


class CategoryConflictError(Exception):
    """An action isn't allowed in the category's current state."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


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
    parent: Category | None = None
    if data.parent_id is not None:
        parent = get_category(db, user_id, data.parent_id)
        if parent is None:
            raise ParentNotFoundError
        if parent.parent_id is not None:
            raise CategoryConflictError(
                "Subcategories can't have their own subcategories"
            )
        if parent.is_archived:
            raise CategoryConflictError(
                "Restore the parent category before adding to it"
            )
        if data.classification not in (None, parent.classification):
            raise CategoryConflictError(
                "A subcategory belongs to the same section as its parent"
            )

    section = parent.classification if parent else data.classification
    if section is None:
        raise ValueError("classification is required for a top-level category")

    siblings = (
        Category.parent_id.is_(None)
        if parent is None
        else Category.parent_id == parent.id
    )
    highest = db.scalar(
        select(func.max(Category.sort_order)).where(
            Category.user_id == user_id,
            Category.classification == section,
            siblings,
        )
    )

    # A subcategory looks like its parent unless the request says otherwise.
    chosen = data.model_fields_set
    category = Category(
        user_id=user_id,
        parent_id=parent.id if parent else None,
        name=data.name,
        classification=section,
        icon=parent.icon if parent and "icon" not in chosen else data.icon,
        colour=parent.colour if parent and "colour" not in chosen else data.colour,
        description=data.description,
        sort_order=0 if highest is None else highest + 1,
    )
    db.add(category)
    _flush_or_raise_duplicate(db)
    return category


def update_category(db: Session, category: Category, data: CategoryUpdate) -> Category:
    chosen = data.model_fields_set

    # Validate and apply the move first, so a refused move changes nothing.
    if "parent_id" in chosen and data.parent_id != category.parent_id:
        _move(db, category, data.parent_id)

    if data.name is not None:
        category.name = data.name
    if data.icon is not None:
        category.icon = data.icon
    if data.colour is not None:
        category.colour = data.colour
    if "description" in chosen:
        category.description = data.description or None

    _flush_or_raise_duplicate(db)
    return category


def _move(db: Session, category: Category, new_parent_id: int | None) -> None:
    """Make the category a subcategory of `new_parent_id`, or top-level if None."""
    if new_parent_id is not None:
        if new_parent_id == category.id:
            raise CategoryConflictError("A category can't be its own parent")
        parent = get_category(db, category.user_id, new_parent_id)
        if parent is None:
            raise ParentNotFoundError
        if parent.parent_id is not None:
            raise CategoryConflictError(
                "Subcategories can't have their own subcategories"
            )
        if parent.classification != category.classification:
            raise CategoryConflictError(
                "A subcategory belongs to the same section as its parent"
            )
        if parent.is_archived and not category.is_archived:
            raise CategoryConflictError(
                "Restore the parent category before moving into it"
            )
        has_children = db.scalar(
            select(Category.id).where(Category.parent_id == category.id).limit(1)
        )
        if has_children is not None:
            raise CategoryConflictError(
                "A category with subcategories can't become a subcategory"
            )

    siblings = (
        Category.parent_id.is_(None)
        if new_parent_id is None
        else Category.parent_id == new_parent_id
    )
    highest = db.scalar(
        select(func.max(Category.sort_order)).where(
            Category.user_id == category.user_id,
            Category.classification == category.classification,
            siblings,
        )
    )
    category.parent_id = new_parent_id
    category.sort_order = 0 if highest is None else highest + 1


def reorder_categories(db: Session, user_id: int, ids: list[int]) -> list[Category]:
    """Give one complete group of siblings the order in `ids`."""
    if len(set(ids)) != len(ids):
        raise CategoryConflictError("Each category can only appear once")

    rows = list(
        db.scalars(
            select(Category).where(Category.user_id == user_id, Category.id.in_(ids))
        )
    )
    if len(rows) != len(ids):
        raise CategoryNotFoundError

    first = rows[0]
    if any(
        (row.parent_id, row.classification) != (first.parent_id, first.classification)
        for row in rows
    ):
        raise CategoryConflictError(
            "Only categories in the same group can be reordered together"
        )

    group = (
        Category.parent_id.is_(None)
        if first.parent_id is None
        else Category.parent_id == first.parent_id
    )
    group_size = db.scalar(
        select(func.count())
        .select_from(Category)
        .where(
            Category.user_id == user_id,
            Category.classification == first.classification,
            group,
        )
    )
    if group_size != len(ids):
        raise CategoryConflictError("Include every category in the group")

    by_id = {row.id: row for row in rows}
    ordered = [by_id[category_id] for category_id in ids]
    for position, category in enumerate(ordered):
        category.sort_order = position
    db.flush()
    return ordered


def _flush_or_raise_duplicate(db: Session) -> None:
    # The database's unique indexes are the real guard against duplicates.
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateCategoryError from exc


def _descendant_ids(db: Session, user_id: int, category_id: int) -> list[int]:
    """Every child, grandchild and so on, one level at a time."""
    found: list[int] = []
    frontier = [category_id]
    while frontier:
        frontier = list(
            db.scalars(
                select(Category.id).where(
                    Category.user_id == user_id, Category.parent_id.in_(frontier)
                )
            )
        )
        found.extend(frontier)
    return found


def _set_archived(db: Session, category: Category, archived: bool) -> None:
    ids = [category.id, *_descendant_ids(db, category.user_id, category.id)]
    db.execute(
        update(Category)
        .where(Category.user_id == category.user_id, Category.id.in_(ids))
        .values(is_archived=archived)
    )
    db.flush()


def archive_category(db: Session, category: Category) -> Category:
    _set_archived(db, category, True)
    return category


def restore_category(db: Session, category: Category) -> Category:
    if category.parent_id is not None:
        parent = get_category(db, category.user_id, category.parent_id)
        if parent is not None and parent.is_archived:
            raise CategoryConflictError("Restore the parent category first")
    _set_archived(db, category, False)
    return category


def count_transactions(db: Session, category: Category) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Transaction)
            .where(Transaction.category_id == category.id)
        )
        or 0
    )


def delete_category(
    db: Session,
    category: Category,
    transactions: Literal["keep", "delete"] | None = None,
) -> None:
    """Permanently delete an archived category.

    If it has transactions the caller must say what happens to them (D13, D16):
    "keep" leaves them uncategorised, "delete" removes them. Without a choice
    nothing is touched. Everything here runs in the caller's transaction, so a
    failure can't delete the transactions but keep the category, or the reverse.
    """
    if not category.is_archived:
        raise CategoryConflictError("Archive this category before deleting it")
    has_children = db.scalar(
        select(Category.id).where(Category.parent_id == category.id).limit(1)
    )
    if has_children is not None:
        raise CategoryConflictError("Delete or move its subcategories first")

    used_by_plan = db.scalar(
        select(PaymentPlan.id).where(PaymentPlan.category_id == category.id).limit(1)
    )
    if used_by_plan is not None:
        raise CategoryConflictError(
            "A payment plan uses this category. Change or delete the plan first."
        )

    count = count_transactions(db, category)
    if count > 0:
        if transactions is None:
            noun = "transaction" if count == 1 else "transactions"
            raise CategoryConflictError(
                f"This category has {count} {noun}. Choose to keep them or delete them."
            )
        owned = Transaction.category_id == category.id
        if transactions == "delete":
            db.execute(
                delete(Transaction).where(
                    owned, Transaction.user_id == category.user_id
                )
            )
        else:
            db.execute(
                update(Transaction)
                .where(owned, Transaction.user_id == category.user_id)
                .values(category_id=None)
            )

    db.delete(category)
    db.flush()
