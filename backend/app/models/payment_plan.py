# backend/app/models/payment_plan.py
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class PaymentPlan(Base):
    """A rule for a repeating payment (D19): it stores the rule, not the dates.

    Upcoming and overdue payments are worked out when asked for. Only payments
    that were paid or skipped are stored (see PlanPayment).
    """

    __tablename__ = "payment_plans"
    __table_args__ = (
        # All three types share this table; 4.1 only creates bills.
        CheckConstraint(
            "plan_type in ('bill', 'debt', 'investment')", name="plan_type_valid"
        ),
        CheckConstraint(
            "frequency in ('weekly', 'fortnightly', 'monthly', 'quarterly', 'yearly')",
            name="frequency_valid",
        ),
        # The planned amount is the size of the payment; paying it makes money
        # out, so the plan stores it positive and the transaction gets the sign.
        CheckConstraint("amount_cents > 0", name="amount_positive"),
        CheckConstraint(
            "end_date is null or end_date >= start_date", name="end_after_start"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # RESTRICT: a category can't be deleted while a plan pays into it. The
    # categories service checks first and gives a readable 409.
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), index=True
    )
    plan_type: Mapped[str] = mapped_column(String(20), default="bill")
    name: Mapped[str] = mapped_column(String(100))
    amount_cents: Mapped[int] = mapped_column(BigInteger)
    frequency: Mapped[str] = mapped_column(String(20))
    # The first due date, and the anchor for every later one (month-end clamping
    # is always worked out from this day, so Jan 31 gives Feb 28, then Mar 31).
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class PlanPayment(Base):
    """One due date that was paid or skipped. One due date has one record."""

    __tablename__ = "plan_payments"
    __table_args__ = (
        UniqueConstraint("plan_id", "due_date"),
        CheckConstraint("status in ('paid', 'skipped')", name="status_valid"),
        # A paid record knows what and when; a skipped one has neither.
        CheckConstraint(
            "(status = 'paid' and amount_cents is not null and paid_on is not null)"
            " or (status = 'skipped' and amount_cents is null and paid_on is null)",
            name="paid_has_amount",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(
        ForeignKey("payment_plans.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    due_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10))
    # The amount and day actually paid, kept here as well as on the transaction
    # so the plan's totals survive someone deleting the transaction later.
    amount_cents: Mapped[int | None] = mapped_column(BigInteger)
    paid_on: Mapped[date | None] = mapped_column(Date)
    transaction_id: Mapped[int | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class DebtTerms(Base):
    """The loan terms of a debt plan: one row per debt plan.

    Kept in its own table so payment_plans stays the same shape for every plan
    type. The schedule itself is never stored (D19); it is worked out from these
    terms, the rate history and the payments (D20).
    """

    __tablename__ = "debt_terms"
    __table_args__ = (
        CheckConstraint("principal_cents > 0", name="principal_positive"),
        # Basis points: 1175 is 11.75%. Capped at 100%.
        CheckConstraint("rate_bp >= 0 and rate_bp <= 10000", name="rate_in_range"),
        CheckConstraint(
            "term_months >= 1 and term_months <= 600", name="term_in_range"
        ),
        CheckConstraint(
            "instalment_mode in ('keep_end_date', 'keep_instalment')",
            name="instalment_mode_valid",
        ),
    )

    plan_id: Mapped[int] = mapped_column(
        ForeignKey("payment_plans.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    principal_cents: Mapped[int] = mapped_column(BigInteger)
    rate_bp: Mapped[int] = mapped_column(Integer)
    term_months: Mapped[int] = mapped_column(Integer)
    instalment_mode: Mapped[str] = mapped_column(String(20), default="keep_end_date")


class DebtRateChange(Base):
    """From `effective_date` the loan's annual rate is `rate_bp`. History is kept."""

    __tablename__ = "debt_rate_changes"
    __table_args__ = (
        UniqueConstraint("plan_id", "effective_date"),
        CheckConstraint(
            "rate_bp >= 0 and rate_bp <= 10000", name="change_rate_in_range"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(
        ForeignKey("payment_plans.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    effective_date: Mapped[date] = mapped_column(Date)
    rate_bp: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
