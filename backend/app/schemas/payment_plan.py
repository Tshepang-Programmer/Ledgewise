# backend/app/schemas/payment_plan.py
from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.payment_plan import PaymentPlan
from app.schemas.transaction import MAX_AMOUNT_CENTS
from app.services.schedule import Frequency

PlanName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
# The size of one payment: always positive (the plan is money out).
PlanAmount = Annotated[int, Field(gt=0, le=MAX_AMOUNT_CENTS)]


class PlanCreate(BaseModel):
    name: PlanName
    category_id: int
    amount_cents: PlanAmount
    frequency: Frequency
    start_date: date
    end_date: date | None = None

    @model_validator(mode="after")
    def end_is_not_before_start(self) -> Self:
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date can't be before start_date")
        return self


class PlanUpdate(BaseModel):
    """A partial update. `end_date: null` means "no end date" (ongoing)."""

    name: PlanName | None = None
    category_id: int | None = None
    amount_cents: PlanAmount | None = None
    frequency: Frequency | None = None
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def check_fields_sent(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Send at least one field to change")
        for name in ("name", "category_id", "amount_cents", "frequency", "start_date"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} can't be null")
        return self


class PayRequest(BaseModel):
    """Mark one due date paid. Amount and day default to the plan's amount and today."""

    due_date: date
    amount_cents: PlanAmount | None = None
    paid_on: date | None = None


class SkipRequest(BaseModel):
    due_date: date


class PlanStats(BaseModel):
    payments_completed: int
    total_paid_cents: int
    # The earliest due date with no payment or skip recorded. It can be in the
    # past, which means it is overdue.
    next_due_date: date | None
    # Due dates still unresolved, only for plans that have an end date.
    remaining_payments: int | None
    paid_this_month: int
    paid_this_year: int


class PlanRead(BaseModel):
    id: int
    plan_type: str
    name: str
    category_id: int
    amount_cents: int
    frequency: str
    start_date: date
    end_date: date | None
    stats: PlanStats

    @classmethod
    def from_plan(cls, plan: PaymentPlan, stats: PlanStats) -> Self:
        return cls(
            id=plan.id,
            plan_type=plan.plan_type,
            name=plan.name,
            category_id=plan.category_id,
            amount_cents=plan.amount_cents,
            frequency=plan.frequency,
            start_date=plan.start_date,
            end_date=plan.end_date,
            stats=stats,
        )


class PaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plan_id: int
    due_date: date
    status: str
    amount_cents: int | None
    paid_on: date | None
    transaction_id: int | None
    created_at: datetime


class UpcomingItem(BaseModel):
    plan_id: int
    plan_name: str
    category_id: int
    due_date: date
    amount_cents: int
    status: Literal["overdue", "upcoming"]


class CalendarItem(BaseModel):
    """One due date on the calendar, whatever has happened to it."""

    plan_id: int
    plan_name: str
    category_id: int
    due_date: date
    # What was actually paid for a paid item; otherwise the planned amount.
    amount_cents: int
    status: Literal["paid", "skipped", "overdue", "upcoming"]
    paid_on: date | None = None
