# backend/app/services/payment_plans.py
from collections import defaultdict
from datetime import date, timedelta
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Classification
from app.models.payment_plan import PaymentPlan, PlanPayment
from app.schemas.payment_plan import (
    CalendarItem,
    PayRequest,
    PlanCreate,
    PlanStats,
    PlanUpdate,
    UpcomingItem,
)
from app.schemas.transaction import TransactionCreate
from app.services import schedule
from app.services import transactions as transaction_service
from app.services.categories import get_category


class PlanRuleError(Exception):
    """A rule was broken. The router turns this into an HTTP error with this status."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


# --- lookups ---------------------------------------------------------------


def get_plan(db: Session, user_id: int, plan_id: int) -> PaymentPlan | None:
    """The one place a single plan is looked up: always filtered by owner (D7)."""
    return db.scalar(
        select(PaymentPlan).where(
            PaymentPlan.id == plan_id, PaymentPlan.user_id == user_id
        )
    )


def list_plans(db: Session, user_id: int) -> list[PaymentPlan]:
    return list(
        db.scalars(
            select(PaymentPlan)
            .where(PaymentPlan.user_id == user_id)
            .order_by(func.lower(PaymentPlan.name), PaymentPlan.id)
        )
    )


def list_payments(db: Session, plan: PaymentPlan) -> list[PlanPayment]:
    return list(
        db.scalars(
            select(PlanPayment)
            .where(PlanPayment.plan_id == plan.id, PlanPayment.user_id == plan.user_id)
            .order_by(PlanPayment.due_date.desc(), PlanPayment.id.desc())
        )
    )


def _payments_by_plan(db: Session, user_id: int) -> dict[int, list[PlanPayment]]:
    grouped: dict[int, list[PlanPayment]] = defaultdict(list)
    for payment in db.scalars(
        select(PlanPayment).where(PlanPayment.user_id == user_id)
    ):
        grouped[payment.plan_id].append(payment)
    return grouped


# --- the category rule -----------------------------------------------------


def _check_bill_category(db: Session, user_id: int, category_id: int) -> None:
    """A bill pays into an active Expenses category of the user's own."""
    category = get_category(db, user_id, category_id)
    if category is None:
        raise PlanRuleError(404, "Category not found")
    if category.is_archived:
        raise PlanRuleError(
            409, "That category is archived. Restore it or pick another."
        )
    if category.classification != Classification.EXPENSE:
        raise PlanRuleError(422, "A bill needs a category from the Expenses section")


# --- plans -----------------------------------------------------------------


def create_plan(db: Session, user_id: int, payload: PlanCreate) -> PaymentPlan:
    _check_bill_category(db, user_id, payload.category_id)
    plan = PaymentPlan(
        user_id=user_id,
        category_id=payload.category_id,
        plan_type="bill",
        name=payload.name,
        amount_cents=payload.amount_cents,
        frequency=payload.frequency,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    db.add(plan)
    db.flush()
    return plan


def update_plan(db: Session, plan: PaymentPlan, payload: PlanUpdate) -> PaymentPlan:
    sent = payload.model_fields_set

    if payload.category_id is not None and payload.category_id != plan.category_id:
        _check_bill_category(db, plan.user_id, payload.category_id)
        plan.category_id = payload.category_id
    if payload.name is not None:
        plan.name = payload.name
    if payload.amount_cents is not None:
        plan.amount_cents = payload.amount_cents
    if payload.frequency is not None:
        plan.frequency = payload.frequency
    if payload.start_date is not None:
        plan.start_date = payload.start_date
    if "end_date" in sent:
        plan.end_date = payload.end_date

    # The start and end dates can each change, so check the pair after the fact.
    if plan.end_date is not None and plan.end_date < plan.start_date:
        raise PlanRuleError(422, "The end date can't be before the start date")

    db.flush()
    return plan


def delete_plan(db: Session, plan: PaymentPlan) -> None:
    """Delete the plan and its payment records. The transactions it created stay:
    they are real money that moved."""
    db.delete(plan)
    db.flush()


# --- numbers for one plan --------------------------------------------------


def compute_stats(
    plan: PaymentPlan, payments: list[PlanPayment], today: date
) -> PlanStats:
    resolved = {payment.due_date for payment in payments}
    paid = [payment for payment in payments if payment.status == "paid"]

    next_due: date | None = None
    for n in range(schedule.MAX_OCCURRENCES):
        due = schedule.nth_occurrence(plan.start_date, plan.frequency, n)
        if plan.end_date is not None and due > plan.end_date:
            break
        if due not in resolved:
            next_due = due
            break

    remaining: int | None = None
    if plan.end_date is not None:
        every = schedule.occurrences(
            plan.start_date, plan.frequency, plan.end_date, plan.end_date
        )
        remaining = sum(1 for due in every if due not in resolved)

    return PlanStats(
        payments_completed=len(paid),
        total_paid_cents=sum(payment.amount_cents or 0 for payment in paid),
        next_due_date=next_due,
        remaining_payments=remaining,
        paid_this_month=sum(
            1
            for p in paid
            if p.paid_on
            and (p.paid_on.year, p.paid_on.month) == (today.year, today.month)
        ),
        paid_this_year=sum(
            1 for p in paid if p.paid_on and p.paid_on.year == today.year
        ),
    )


def plans_with_stats(
    db: Session, user_id: int, today: date
) -> list[tuple[PaymentPlan, PlanStats]]:
    payments = _payments_by_plan(db, user_id)
    return [
        (plan, compute_stats(plan, payments.get(plan.id, []), today))
        for plan in list_plans(db, user_id)
    ]


def plan_stats(db: Session, plan: PaymentPlan, today: date) -> PlanStats:
    return compute_stats(plan, list_payments(db, plan), today)


# --- upcoming and overdue --------------------------------------------------


def upcoming_items(
    db: Session, user_id: int, today: date, days: int
) -> list[UpcomingItem]:
    """Every due date up to `days` from today that is neither paid nor skipped.
    Dates before today are overdue, including ones before the plan was created."""
    horizon = today + timedelta(days=days)
    payments = _payments_by_plan(db, user_id)
    items: list[UpcomingItem] = []
    for plan in list_plans(db, user_id):
        resolved = {payment.due_date for payment in payments.get(plan.id, [])}
        for due in schedule.occurrences(
            plan.start_date, plan.frequency, horizon, plan.end_date
        ):
            if due in resolved:
                continue
            items.append(
                UpcomingItem(
                    plan_id=plan.id,
                    plan_name=plan.name,
                    category_id=plan.category_id,
                    due_date=due,
                    amount_cents=plan.amount_cents,
                    status="overdue" if due < today else "upcoming",
                )
            )
    items.sort(key=lambda item: (item.due_date, item.plan_name.lower(), item.plan_id))
    return items


# --- the calendar ----------------------------------------------------------

MAX_CALENDAR_DAYS = 400  # a year view plus the days around it


def calendar_items(
    db: Session, user_id: int, today: date, start: date, end: date
) -> list[CalendarItem]:
    """Every due date from `start` to `end`, paid and skipped ones included.

    Upcoming is for what still needs doing; the calendar is for looking at a
    period, so it also shows what already happened. A payment record whose date
    no longer fits the plan's rule (the plan was edited later) is still shown,
    because it really happened.
    """
    payments = _payments_by_plan(db, user_id)
    items: list[CalendarItem] = []
    for plan in list_plans(db, user_id):
        records = {payment.due_date: payment for payment in payments.get(plan.id, [])}
        seen: set[date] = set()
        for due in schedule.occurrences(
            plan.start_date, plan.frequency, end, plan.end_date
        ):
            if due < start:
                continue
            seen.add(due)
            items.append(_calendar_item(plan, due, records.get(due), today))
        for due, record in records.items():
            if start <= due <= end and due not in seen:
                items.append(_calendar_item(plan, due, record, today))
    items.sort(key=lambda item: (item.due_date, item.plan_name.lower(), item.plan_id))
    return items


def _calendar_item(
    plan: PaymentPlan, due: date, record: PlanPayment | None, today: date
) -> CalendarItem:
    status: Literal["paid", "skipped", "overdue", "upcoming"]
    if record is not None and record.status == "paid":
        status = "paid"
    elif record is not None:
        status = "skipped"
    else:
        status = "overdue" if due < today else "upcoming"
    amount = (
        record.amount_cents if record and record.amount_cents else plan.amount_cents
    )
    return CalendarItem(
        plan_id=plan.id,
        plan_name=plan.name,
        category_id=plan.category_id,
        due_date=due,
        amount_cents=amount,
        status=status,
        paid_on=record.paid_on if record else None,
    )


# --- paying and skipping ---------------------------------------------------


def _check_due_date(db: Session, plan: PaymentPlan, due_date: date) -> None:
    if not schedule.is_occurrence(
        plan.start_date, plan.frequency, due_date, plan.end_date
    ):
        raise PlanRuleError(422, "That date isn't a due date for this plan")
    existing = db.scalar(
        select(PlanPayment).where(
            PlanPayment.plan_id == plan.id, PlanPayment.due_date == due_date
        )
    )
    if existing is not None:
        what = "paid" if existing.status == "paid" else "skipped"
        raise PlanRuleError(409, f"That payment is already {what}")


def pay_due_date(
    db: Session, plan: PaymentPlan, payload: PayRequest, today: date
) -> PlanPayment:
    """Mark one due date paid: records the payment and creates the transaction
    (money out, in the plan's category) for what was actually paid."""
    _check_due_date(db, plan, payload.due_date)
    amount = (
        payload.amount_cents if payload.amount_cents is not None else plan.amount_cents
    )
    paid_on = payload.paid_on or today

    try:
        transaction = transaction_service.create_transaction(
            db,
            plan.user_id,
            TransactionCreate(
                amount_cents=-amount,  # D15: money out is negative
                occurred_on=paid_on,
                description=plan.name,
                category_id=plan.category_id,
            ),
        )
    except (
        transaction_service.CategoryArchivedError,
        transaction_service.CategoryNotFoundError,
    ):
        raise PlanRuleError(
            409,
            "The plan's category is archived. Restore it or change the plan's "
            "category.",
        ) from None

    payment = PlanPayment(
        plan_id=plan.id,
        user_id=plan.user_id,
        due_date=payload.due_date,
        status="paid",
        amount_cents=amount,
        paid_on=paid_on,
        transaction_id=transaction.id,
    )
    return _save_payment(db, payment)


def skip_due_date(db: Session, plan: PaymentPlan, due_date: date) -> PlanPayment:
    _check_due_date(db, plan, due_date)
    payment = PlanPayment(
        plan_id=plan.id, user_id=plan.user_id, due_date=due_date, status="skipped"
    )
    return _save_payment(db, payment)


def _save_payment(db: Session, payment: PlanPayment) -> PlanPayment:
    db.add(payment)
    try:
        db.flush()
    except IntegrityError:
        # Two requests for the same due date at once: the unique constraint wins.
        raise PlanRuleError(409, "That payment is already recorded") from None
    return payment


def undo_skip(db: Session, plan: PaymentPlan, due_date: date) -> None:
    payment = db.scalar(
        select(PlanPayment).where(
            PlanPayment.plan_id == plan.id, PlanPayment.due_date == due_date
        )
    )
    if payment is None:
        raise PlanRuleError(404, "No payment is recorded for that date")
    if payment.status != "skipped":
        raise PlanRuleError(409, "That payment was paid, not skipped")
    db.delete(payment)
    db.flush()
