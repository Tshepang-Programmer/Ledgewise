# backend/app/models/budget.py
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Budget(Base):
    """A standing limit for one category (D42, D44).

    The limit is the only thing stored. Spent and planned are worked out from the
    transactions and payment plans whenever a month is asked for (D43, D45).
    """

    __tablename__ = "budgets"
    __table_args__ = (
        # One budget per category: a second one would only ever disagree.
        UniqueConstraint("user_id", "category_id", name="uq_budgets_user_category"),
        CheckConstraint("amount_cents > 0", name="amount_positive"),
        # Only monthly exists today; the column lets weekly or yearly arrive later.
        CheckConstraint("period in ('monthly')", name="period_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # CASCADE: deleting a category deletes its budget. A budget has no meaning
    # without its category, and keeping it would leave a limit on nothing.
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"), index=True
    )
    amount_cents: Mapped[int] = mapped_column(BigInteger)
    period: Mapped[str] = mapped_column(String(10), default="monthly")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )