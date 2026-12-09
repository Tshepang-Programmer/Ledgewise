"""One-off: give every user who has no categories the default set.

Run from backend/:   python -m scripts.provision_default_categories
"""

from sqlalchemy import select

from app.db import SessionLocal
from app.models.category import Category
from app.models.user import User
from app.services.categories import create_default_categories


def main() -> None:
    with SessionLocal() as db:
        for user in db.scalars(select(User)):
            has_categories = db.scalar(
                select(Category.id).where(Category.user_id == user.id).limit(1)
            )
            if has_categories is not None:
                print(f"{user.email}: already has categories, skipped")
                continue
            created = create_default_categories(db, user.id)
            print(f"{user.email}: created {created} categories")
        db.commit()


if __name__ == "__main__":
    main()
