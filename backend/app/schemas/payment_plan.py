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
    # Loans are made through /payment-plans/debts, so only these two are allowed here.
    plan_type: Literal["bill", "investment"] = "bill"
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


InstalmentModeName = Literal["keep_end_date", "keep_instalment"]
# Annual rate in basis points: 1175 is 11.75%. Whole numbers, never floats.
RateBp = Annotated[int, Field(ge=0, le=10_000)]
TermMonths = Annotated[int, Field(ge=1, le=600)]


class DebtSummary(BaseModel):
    """The headline numbers for a debt plan, as of today."""

    principal_cents: int
    rate_bp: int  # the rate in force today
    starting_rate_bp: int  # the rate the loan began with
    term_months: int
    instalment_mode: InstalmentModeName
    balance_cents: int
    principal_repaid_cents: int
    interest_so_far_cents: int
    interest_to_come_cents: int
    instalment_cents: int  # the next scheduled payment; 0 once repaid
    payments_remaining: int
    payoff_date: date | None
    never_paid_off: bool  # the payments don't cover the interest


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
    debt: DebtSummary | None = None

    @classmethod
    def from_plan(
        cls, plan: PaymentPlan, stats: PlanStats, debt: DebtSummary | None = None
    ) -> Self:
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
            debt=debt,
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


class DebtPlanCreate(BaseModel):
    name: PlanName
    category_id: int
    principal_cents: PlanAmount
    rate_bp: RateBp
    term_months: TermMonths
    first_payment_date: date
    instalment_mode: InstalmentModeName = "keep_end_date"


class DebtUpdate(BaseModel):
    """Change a loan's terms. Only the repayment mode can change once payments
    exist; use a rate change for the rate."""

    principal_cents: PlanAmount | None = None
    rate_bp: RateBp | None = None
    term_months: TermMonths | None = None
    first_payment_date: date | None = None
    instalment_mode: InstalmentModeName | None = None

    @model_validator(mode="after")
    def check_fields_sent(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Send at least one field to change")
        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} can't be null")
        return self


class RateChangeCreate(BaseModel):
    effective_date: date
    rate_bp: RateBp


class RateChangeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plan_id: int
    effective_date: date
    rate_bp: int


class ScheduleRow(BaseModel):
    number: int
    due_date: date
    rate_bp: int
    opening_cents: int
    interest_cents: int
    scheduled_cents: int
    payment_cents: int
    principal_cents: int
    closing_cents: int
    status: Literal["paid", "skipped", "overdue", "scheduled"]


class AmortisationRead(BaseModel):
    summary: DebtSummary
    rows: list[ScheduleRow]


class DebtPreview(BaseModel):
    """What a loan would cost, worked out before anything is saved."""

    instalment_cents: int
    total_interest_cents: int
    total_paid_cents: int


class ExtraPaymentOutcome(BaseModel):
    """One way a loan could play out. All savings are against today's schedule."""

    key: Literal["finish_sooner", "lower_instalment"]
    title: str
    payoff_date: date | None
    payments_remaining: int
    instalment_cents: int
    interest_to_come_cents: int
    interest_saved_cents: int
    months_saved: int
    extra_paid_cents: int


class ExtraPaymentProjection(BaseModel):
    """Nothing here is saved: it is a what-if built from the current schedule."""

    kind: Literal["once", "monthly"]
    extra_cents: int
    from_date: date
    baseline: ExtraPaymentOutcome
    outcomes: list[ExtraPaymentOutcome]
    assumptions: list[str]


class RateOutcome(BaseModel):
    payoff_date: date | None
    payments_remaining: int
    instalment_cents: int
    interest_to_come_cents: int


class RateProjection(BaseModel):
    """What a different interest rate would do. Nothing is saved.

    The `*_change` fields are the new plan minus today's plan, so a positive
    number means more (a higher instalment, more interest, a later finish).
    """

    rate_bp: int
    from_date: date
    instalment_mode: Literal["keep_end_date", "keep_instalment"]
    baseline: RateOutcome
    scenario: RateOutcome
    instalment_change_cents: int
    interest_change_cents: int
    months_change: int
    assumptions: list[str]


class PriceProjection(BaseModel):
    """What a bill costs over the next 12 months at a new price. Nothing is saved."""

    from_date: date
    to_date: date
    payments_in_window: int
    current_amount_cents: int
    new_amount_cents: int
    current_total_cents: int
    new_total_cents: int
    extra_cost_cents: int  # new total minus current total; negative = a saving
    assumptions: list[str]
