# backend/app/services/payment_plans.py
from collections import defaultdict
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal, cast

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Classification
from app.models.payment_plan import DebtRateChange, DebtTerms, PaymentPlan, PlanPayment
from app.schemas.payment_plan import (
    AmortisationRead,
    CalendarItem,
    DebtPlanCreate,
    DebtPreview,
    DebtSummary,
    DebtUpdate,
    ExtraPaymentOutcome,
    ExtraPaymentProjection,
    PayRequest,
    PlanCreate,
    PlanRead,
    PlanStats,
    PlanUpdate,
    PriceProjection,
    RateChangeCreate,
    RateOutcome,
    RateProjection,
    ScheduleRow,
    UpcomingItem,
)
from app.schemas.transaction import TransactionCreate
from app.services import amortisation, schedule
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


# --- debt data and timelines -----------------------------------------------


@dataclass(frozen=True)
class DebtData:
    terms: DebtTerms
    changes: list[DebtRateChange]


def _debts_by_plan(db: Session, user_id: int) -> dict[int, DebtData]:
    changes: dict[int, list[DebtRateChange]] = defaultdict(list)
    for change in db.scalars(
        select(DebtRateChange)
        .where(DebtRateChange.user_id == user_id)
        .order_by(DebtRateChange.effective_date)
    ):
        changes[change.plan_id].append(change)
    return {
        terms.plan_id: DebtData(terms, changes.get(terms.plan_id, []))
        for terms in db.scalars(select(DebtTerms).where(DebtTerms.user_id == user_id))
    }


def _debt_for(db: Session, plan: PaymentPlan) -> DebtData | None:
    if plan.plan_type != "debt":
        return None
    terms = db.get(DebtTerms, plan.id)
    if terms is None:
        return None
    return DebtData(terms, list_rate_changes(db, plan))


@dataclass(frozen=True)
class Timeline:
    """When a plan's due dates stop, and what each one is planned to cost.

    A bill is flat: the same amount until its end date, if it has one. A debt
    takes both from its amortisation schedule: each month's instalment can
    differ after a rate change, and the dates stop once the loan is repaid.
    """

    end: date | None
    default_amount_cents: int
    amounts: dict[date, int] = field(default_factory=dict)
    rows: list[amortisation.Row] = field(default_factory=list)
    debt: DebtSummary | None = None

    def amount_for(self, due: date) -> int:
        return self.amounts.get(due, self.default_amount_cents)


def _current_rate(data: DebtData, today: date) -> int:
    rate = data.terms.rate_bp
    for change in data.changes:  # ordered by date
        if change.effective_date <= today:
            rate = change.rate_bp
    return rate


def _build_rows(
    plan: PaymentPlan,
    data: DebtData,
    payments: list[PlanPayment],
    today: date,
    *,
    extras: Mapping[date, int] | None = None,
    recalculate_after: Collection[date] = (),
    hypothetical: amortisation.RateChange | None = None,
) -> list[amortisation.Row]:
    actuals = {
        payment.due_date: (
            amortisation.Actual("paid", payment.amount_cents or 0)
            if payment.status == "paid"
            else amortisation.Actual("skipped")
        )
        for payment in payments
    }
    rate_changes = [
        amortisation.RateChange(change.effective_date, change.rate_bp)
        for change in data.changes
        if hypothetical is None or change.effective_date != hypothetical.effective
    ]
    if hypothetical is not None:
        rate_changes.append(hypothetical)
        rate_changes.sort(key=lambda change: change.effective)
    return amortisation.build_schedule(
        principal_cents=data.terms.principal_cents,
        rate_bp=data.terms.rate_bp,
        term_months=data.terms.term_months,
        start_date=plan.start_date,
        mode=cast(amortisation.InstalmentMode, data.terms.instalment_mode),
        rate_changes=rate_changes,
        actuals=actuals,
        extras=extras,
        recalculate_after=recalculate_after,
        today=today,
    )


def _timeline(
    plan: PaymentPlan,
    payments: list[PlanPayment],
    data: DebtData | None,
    today: date,
) -> Timeline:
    if plan.plan_type != "debt" or data is None:
        return Timeline(end=plan.end_date, default_amount_cents=plan.amount_cents)

    rows = _build_rows(plan, data, payments, today)
    summary = amortisation.summarise(rows, data.terms.principal_cents)
    debt = DebtSummary(
        principal_cents=data.terms.principal_cents,
        rate_bp=_current_rate(data, today),
        starting_rate_bp=data.terms.rate_bp,
        term_months=data.terms.term_months,
        instalment_mode=cast(
            Literal["keep_end_date", "keep_instalment"], data.terms.instalment_mode
        ),
        balance_cents=summary.balance_cents,
        principal_repaid_cents=summary.principal_repaid_cents,
        interest_so_far_cents=summary.interest_so_far_cents,
        interest_to_come_cents=summary.interest_to_come_cents,
        instalment_cents=summary.instalment_cents,
        payments_remaining=summary.payments_remaining,
        payoff_date=summary.payoff_date,
        never_paid_off=summary.payoff_date is None,
    )
    return Timeline(
        end=summary.payoff_date,
        default_amount_cents=rows[-1].scheduled_cents,
        amounts={row.due_date: row.scheduled_cents for row in rows},
        rows=rows,
        debt=debt,
    )


def _timeline_for(db: Session, plan: PaymentPlan, today: date) -> Timeline:
    return _timeline(plan, list_payments(db, plan), _debt_for(db, plan), today)


# --- the category rule -----------------------------------------------------

_SECTION_FOR_TYPE = {
    "bill": Classification.EXPENSE,
    "debt": Classification.DEBT,
    "investment": Classification.INVESTMENT,
}
_SECTION_NAME = {"bill": "Expenses", "debt": "Debt", "investment": "Investments"}
_PLAN_WORD = {
    "bill": "A bill",
    "debt": "A debt plan",
    "investment": "An investment plan",
}


def _check_plan_category(
    db: Session, user_id: int, category_id: int, plan_type: str
) -> None:
    """A plan pays into an active category of the user's own, from the section
    that matches its type: Expenses for a bill, Debt for a debt plan, Investments
    for an investment plan."""
    category = get_category(db, user_id, category_id)
    if category is None:
        raise PlanRuleError(404, "Category not found")
    if category.is_archived:
        raise PlanRuleError(
            409, "That category is archived. Restore it or pick another."
        )
    if category.classification != _SECTION_FOR_TYPE[plan_type]:
        raise PlanRuleError(
            422,
            f"{_PLAN_WORD[plan_type]} needs a category from the "
            f"{_SECTION_NAME[plan_type]} section",
        )


# --- plans -----------------------------------------------------------------


def create_plan(db: Session, user_id: int, payload: PlanCreate) -> PaymentPlan:
    _check_plan_category(db, user_id, payload.category_id, payload.plan_type)
    plan = PaymentPlan(
        user_id=user_id,
        category_id=payload.category_id,
        plan_type=payload.plan_type,
        name=payload.name,
        amount_cents=payload.amount_cents,
        frequency=payload.frequency,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    db.add(plan)
    db.flush()
    return plan


def _first_instalment(principal_cents: int, rate_bp: int, term_months: int) -> int:
    # The plan row needs a positive amount; a tiny loan can round to zero cents.
    return max(
        1, amortisation.monthly_instalment(principal_cents, rate_bp, term_months)
    )


def preview_debt(principal_cents: int, rate_bp: int, term_months: int) -> DebtPreview:
    """The instalment and total interest for a loan paid exactly as planned.

    Uses the same maths as a saved plan, so the number you see while filling in
    the form is the number you get. Nothing is stored.
    """
    when = date(2000, 1, 1)
    rows = amortisation.build_schedule(
        principal_cents=principal_cents,
        rate_bp=rate_bp,
        term_months=term_months,
        start_date=when,
        today=when,  # every row is "scheduled": nothing has happened yet
    )
    interest = sum(row.interest_cents for row in rows)
    return DebtPreview(
        instalment_cents=_first_instalment(principal_cents, rate_bp, term_months),
        total_interest_cents=interest,
        total_paid_cents=sum(row.payment_cents for row in rows),
    )


def create_debt_plan(db: Session, user_id: int, payload: DebtPlanCreate) -> PaymentPlan:
    _check_plan_category(db, user_id, payload.category_id, "debt")
    plan = PaymentPlan(
        user_id=user_id,
        category_id=payload.category_id,
        plan_type="debt",
        name=payload.name,
        # The first instalment, kept on the plan row for reference. The schedule
        # is always worked out from the terms, never read back from here.
        amount_cents=_first_instalment(
            payload.principal_cents, payload.rate_bp, payload.term_months
        ),
        frequency="monthly",
        start_date=payload.first_payment_date,
        end_date=None,
    )
    db.add(plan)
    db.flush()
    db.add(
        DebtTerms(
            plan_id=plan.id,
            user_id=user_id,
            principal_cents=payload.principal_cents,
            rate_bp=payload.rate_bp,
            term_months=payload.term_months,
            instalment_mode=payload.instalment_mode,
        )
    )
    db.flush()
    return plan


_LOAN_TERM_FIELDS = ("amount_cents", "frequency", "start_date", "end_date")


def update_plan(db: Session, plan: PaymentPlan, payload: PlanUpdate) -> PaymentPlan:
    sent = payload.model_fields_set

    if plan.plan_type == "debt" and any(name in sent for name in _LOAN_TERM_FIELDS):
        raise PlanRuleError(
            422, "A debt plan's loan terms are changed from its loan settings"
        )

    if payload.category_id is not None and payload.category_id != plan.category_id:
        _check_plan_category(db, plan.user_id, payload.category_id, plan.plan_type)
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
    """Delete the plan and its payment records (and, for a debt, its loan terms
    and rate history). The transactions it created stay: they are real money
    that moved."""
    db.delete(plan)
    db.flush()


# --- debt: loan settings and rate changes ----------------------------------


def _require_debt(plan: PaymentPlan) -> None:
    if plan.plan_type != "debt":
        raise PlanRuleError(409, "This plan isn't a debt plan")


def update_debt(db: Session, plan: PaymentPlan, payload: DebtUpdate) -> PaymentPlan:
    _require_debt(plan)
    terms = db.get(DebtTerms, plan.id)
    if terms is None:  # a debt plan always has terms; this guards a broken row
        raise PlanRuleError(409, "This debt plan has no loan terms")
    sent = payload.model_fields_set

    changes_terms = bool(
        sent & {"principal_cents", "rate_bp", "term_months", "first_payment_date"}
    )
    if changes_terms:
        has_payments = db.scalar(
            select(PlanPayment.id).where(PlanPayment.plan_id == plan.id).limit(1)
        )
        if has_payments is not None:
            raise PlanRuleError(
                409,
                "Payments are already recorded, so the loan terms can't change. "
                "Record a rate change instead, or delete the plan and start again.",
            )

    if "first_payment_date" in sent and payload.first_payment_date is not None:
        earliest_change = db.scalar(
            select(func.min(DebtRateChange.effective_date)).where(
                DebtRateChange.plan_id == plan.id
            )
        )
        if (
            earliest_change is not None
            and earliest_change <= payload.first_payment_date
        ):
            raise PlanRuleError(
                409, "A rate change is dated on or before that. Delete it first."
            )
        plan.start_date = payload.first_payment_date

    if payload.principal_cents is not None:
        terms.principal_cents = payload.principal_cents
    if payload.rate_bp is not None:
        terms.rate_bp = payload.rate_bp
    if payload.term_months is not None:
        terms.term_months = payload.term_months
    if payload.instalment_mode is not None:
        terms.instalment_mode = payload.instalment_mode

    if changes_terms:
        plan.amount_cents = _first_instalment(
            terms.principal_cents, terms.rate_bp, terms.term_months
        )
    db.flush()
    return plan


def list_rate_changes(db: Session, plan: PaymentPlan) -> list[DebtRateChange]:
    return list(
        db.scalars(
            select(DebtRateChange)
            .where(
                DebtRateChange.plan_id == plan.id,
                DebtRateChange.user_id == plan.user_id,
            )
            .order_by(DebtRateChange.effective_date)
        )
    )


def add_rate_change(
    db: Session, plan: PaymentPlan, payload: RateChangeCreate
) -> DebtRateChange:
    _require_debt(plan)
    if payload.effective_date <= plan.start_date:
        raise PlanRuleError(
            422,
            "A rate change must be dated after the first payment. "
            "To change the starting rate, edit the loan settings.",
        )
    change = DebtRateChange(
        plan_id=plan.id,
        user_id=plan.user_id,
        effective_date=payload.effective_date,
        rate_bp=payload.rate_bp,
    )
    db.add(change)
    try:
        db.flush()
    except IntegrityError:
        raise PlanRuleError(409, "A rate change already exists on that date") from None
    return change


def delete_rate_change(db: Session, plan: PaymentPlan, change_id: int) -> None:
    change = db.scalar(
        select(DebtRateChange).where(
            DebtRateChange.id == change_id,
            DebtRateChange.plan_id == plan.id,
            DebtRateChange.user_id == plan.user_id,
        )
    )
    if change is None:
        raise PlanRuleError(404, "Rate change not found")
    db.delete(change)
    db.flush()


def amortisation_for(db: Session, plan: PaymentPlan, today: date) -> AmortisationRead:
    _require_debt(plan)
    timeline = _timeline_for(db, plan, today)
    if timeline.debt is None:
        raise PlanRuleError(409, "This debt plan has no loan terms")
    return AmortisationRead(
        summary=timeline.debt,
        rows=[
            ScheduleRow(
                number=row.number,
                due_date=row.due_date,
                rate_bp=row.rate_bp,
                opening_cents=row.opening_cents,
                interest_cents=row.interest_cents,
                scheduled_cents=row.scheduled_cents,
                payment_cents=row.payment_cents,
                principal_cents=row.principal_cents,
                closing_cents=row.closing_cents,
                status=row.status,
            )
            for row in timeline.rows
        ],
    )


# --- what-if: paying extra -------------------------------------------------


def _outcome(
    key: Literal["finish_sooner", "lower_instalment"],
    title: str,
    rows: list[amortisation.Row],
    principal_cents: int,
    baseline: amortisation.Summary,
) -> ExtraPaymentOutcome:
    summary = amortisation.summarise(rows, principal_cents)
    # The instalment *after* the extra: the row carrying the extra still shows
    # the old planned amount, so look at the first scheduled row without one.
    after = [r for r in rows if r.status == "scheduled" and r.extra_cents == 0]
    instalment = after[0].scheduled_cents if after else summary.instalment_cents
    return ExtraPaymentOutcome(
        key=key,
        title=title,
        payoff_date=summary.payoff_date,
        payments_remaining=summary.payments_remaining,
        instalment_cents=instalment,
        interest_to_come_cents=summary.interest_to_come_cents,
        interest_saved_cents=baseline.interest_to_come_cents
        - summary.interest_to_come_cents,
        months_saved=baseline.payments_remaining - summary.payments_remaining,
        extra_paid_cents=sum(row.extra_cents for row in rows),
    )


def project_extra_payment(
    db: Session,
    plan: PaymentPlan,
    today: date,
    *,
    extra_cents: int,
    kind: Literal["once", "monthly"],
    from_date: date | None,
) -> ExtraPaymentProjection:
    """What paying extra would do to the rest of the loan. Saves nothing.

    The extra lands on still-scheduled due dates only: what is already paid,
    skipped or missed is history. A one-off goes on the first such date on or
    after `from_date` and gives two outcomes; a monthly extra goes on every one.
    """
    _require_debt(plan)
    data = _debt_for(db, plan)
    if data is None:
        raise PlanRuleError(409, "This debt plan has no loan terms")
    payments = list_payments(db, plan)
    base_rows = _build_rows(plan, data, payments, today)
    principal = data.terms.principal_cents
    base = amortisation.summarise(base_rows, principal)

    ahead = [
        row.due_date
        for row in base_rows
        if row.status == "scheduled"
        and (from_date is None or row.due_date >= from_date)
    ]
    if not ahead:
        raise PlanRuleError(
            409, "There are no payments left on or after that date to add extra to"
        )

    baseline = ExtraPaymentOutcome(
        key="finish_sooner",
        title="As planned",
        payoff_date=base.payoff_date,
        payments_remaining=base.payments_remaining,
        instalment_cents=base.instalment_cents,
        interest_to_come_cents=base.interest_to_come_cents,
        interest_saved_cents=0,
        months_saved=0,
        extra_paid_cents=0,
    )
    assumptions = [
        "Nothing is saved: this is only a what-if.",
        "Your current rate and any rate changes you have entered stay as they are.",
        "Interest is worked out monthly, the same way as your schedule.",
    ]
    outcomes: list[ExtraPaymentOutcome] = []
    first = ahead[0]
    if kind == "once":
        assumptions.append("The extra is paid with the instalment due on that date.")
        sooner = _build_rows(plan, data, payments, today, extras={first: extra_cents})
        outcomes.append(
            _outcome("finish_sooner", "Finish sooner", sooner, principal, base)
        )
        lower = _build_rows(
            plan,
            data,
            payments,
            today,
            extras={first: extra_cents},
            recalculate_after=[first],
        )
        outcomes.append(
            _outcome("lower_instalment", "Lower instalment", lower, principal, base)
        )
    else:
        assumptions.append("The extra is added to every instalment from that date.")
        rows = _build_rows(
            plan, data, payments, today, extras=dict.fromkeys(ahead, extra_cents)
        )
        outcomes.append(
            _outcome("finish_sooner", "Finish sooner", rows, principal, base)
        )

    return ExtraPaymentProjection(
        kind=kind,
        extra_cents=extra_cents,
        from_date=first,
        baseline=baseline,
        outcomes=outcomes,
        assumptions=assumptions,
    )


def _rate_outcome(
    rows: list[amortisation.Row], principal_cents: int, from_date: date
) -> RateOutcome:
    summary = amortisation.summarise(rows, principal_cents)
    # The instalment that applies once the new rate is in force, not the next
    # one due (which may come before the change).
    after = [r for r in rows if r.status == "scheduled" and r.due_date >= from_date]
    instalment = after[0].scheduled_cents if after else summary.instalment_cents
    return RateOutcome(
        payoff_date=summary.payoff_date,
        payments_remaining=summary.payments_remaining,
        instalment_cents=instalment,
        interest_to_come_cents=summary.interest_to_come_cents,
    )


def project_rate(
    db: Session, plan: PaymentPlan, today: date, *, rate_bp: int, from_date: date
) -> RateProjection:
    """What the rest of the loan looks like if the rate became `rate_bp` on
    `from_date`. If a real change already starts that day, this replaces it for
    the what-if only. Saves nothing."""
    _require_debt(plan)
    data = _debt_for(db, plan)
    if data is None:
        raise PlanRuleError(409, "This debt plan has no loan terms")
    if from_date <= plan.start_date:
        raise PlanRuleError(422, "A rate change must be dated after the first payment.")
    payments = list_payments(db, plan)
    principal = data.terms.principal_cents
    base_rows = _build_rows(plan, data, payments, today)
    new_rows = _build_rows(
        plan,
        data,
        payments,
        today,
        hypothetical=amortisation.RateChange(from_date, rate_bp),
    )
    baseline = _rate_outcome(base_rows, principal, from_date)
    scenario = _rate_outcome(new_rows, principal, from_date)
    mode = cast(Literal["keep_end_date", "keep_instalment"], data.terms.instalment_mode)
    if mode == "keep_end_date":
        how = "The loan keeps its end date, so the instalment moves with the rate."
    else:
        how = "The instalment stays the same, so the end date moves with the rate."
    return RateProjection(
        rate_bp=rate_bp,
        from_date=from_date,
        instalment_mode=mode,
        baseline=baseline,
        scenario=scenario,
        instalment_change_cents=scenario.instalment_cents - baseline.instalment_cents,
        interest_change_cents=scenario.interest_to_come_cents
        - baseline.interest_to_come_cents,
        months_change=scenario.payments_remaining - baseline.payments_remaining,
        assumptions=[
            "Nothing is saved: this is only a what-if.",
            how,
            "Payments already made or skipped are not changed.",
        ],
    )


def project_price(
    db: Session,
    plan: PaymentPlan,
    today: date,
    *,
    new_amount_cents: int,
    from_date: date | None,
) -> PriceProjection:
    """What this bill costs over the 12 months from `from_date` (default today)
    at its current price and at `new_amount_cents`. Saves nothing."""
    if plan.plan_type != "bill":
        raise PlanRuleError(409, "A price change only applies to bills")
    start = from_date or today
    window_end = schedule.nth_occurrence(start, "yearly", 1) - timedelta(days=1)
    settled = {payment.due_date for payment in list_payments(db, plan)}
    dues = [
        due
        for due in schedule.occurrences(
            plan.start_date, plan.frequency, window_end, plan.end_date
        )
        if due >= start and due not in settled
    ]
    count = len(dues)
    current_total = plan.amount_cents * count
    new_total = new_amount_cents * count
    return PriceProjection(
        from_date=start,
        to_date=window_end,
        payments_in_window=count,
        current_amount_cents=plan.amount_cents,
        new_amount_cents=new_amount_cents,
        current_total_cents=current_total,
        new_total_cents=new_total,
        extra_cost_cents=new_total - current_total,
        assumptions=[
            "Nothing is saved: this is only a what-if.",
            "Counts the payments due in these 12 months that are not already "
            "paid or skipped.",
            "The new price applies to every one of them.",
        ],
    )


# --- numbers for one plan --------------------------------------------------


def compute_stats(
    plan: PaymentPlan, payments: list[PlanPayment], today: date, end: date | None
) -> PlanStats:
    """`end` is the last due date: the plan's end date for a bill, the payoff
    date for a debt. None means it goes on."""
    resolved = {payment.due_date for payment in payments}
    paid = [payment for payment in payments if payment.status == "paid"]

    next_due: date | None = None
    for n in range(schedule.MAX_OCCURRENCES):
        due = schedule.nth_occurrence(plan.start_date, plan.frequency, n)
        if end is not None and due > end:
            break
        if due not in resolved:
            next_due = due
            break

    remaining: int | None = None
    if end is not None:
        every = schedule.occurrences(plan.start_date, plan.frequency, end, end)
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


def _read(
    plan: PaymentPlan, payments: list[PlanPayment], timeline: Timeline, today: date
) -> PlanRead:
    stats = compute_stats(plan, payments, today, timeline.end)
    return PlanRead.from_plan(plan, stats, timeline.debt)


def plan_reads(db: Session, user_id: int, today: date) -> list[PlanRead]:
    payments = _payments_by_plan(db, user_id)
    debts = _debts_by_plan(db, user_id)
    reads: list[PlanRead] = []
    for plan in list_plans(db, user_id):
        own = payments.get(plan.id, [])
        timeline = _timeline(plan, own, debts.get(plan.id), today)
        reads.append(_read(plan, own, timeline, today))
    return reads


def plan_read(db: Session, plan: PaymentPlan, today: date) -> PlanRead:
    payments = list_payments(db, plan)
    timeline = _timeline(plan, payments, _debt_for(db, plan), today)
    return _read(plan, payments, timeline, today)


# --- upcoming and overdue --------------------------------------------------


def upcoming_items(
    db: Session, user_id: int, today: date, days: int
) -> list[UpcomingItem]:
    """Every due date up to `days` from today that is neither paid nor skipped.
    Dates before today are overdue, including ones before the plan was created."""
    horizon = today + timedelta(days=days)
    payments = _payments_by_plan(db, user_id)
    debts = _debts_by_plan(db, user_id)
    items: list[UpcomingItem] = []
    for plan in list_plans(db, user_id):
        own = payments.get(plan.id, [])
        timeline = _timeline(plan, own, debts.get(plan.id), today)
        resolved = {payment.due_date for payment in own}
        for due in schedule.occurrences(
            plan.start_date, plan.frequency, horizon, timeline.end
        ):
            if due in resolved:
                continue
            items.append(
                UpcomingItem(
                    plan_id=plan.id,
                    plan_name=plan.name,
                    category_id=plan.category_id,
                    due_date=due,
                    amount_cents=timeline.amount_for(due),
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
    debts = _debts_by_plan(db, user_id)
    items: list[CalendarItem] = []
    for plan in list_plans(db, user_id):
        own = payments.get(plan.id, [])
        timeline = _timeline(plan, own, debts.get(plan.id), today)
        records = {payment.due_date: payment for payment in own}
        seen: set[date] = set()
        for due in schedule.occurrences(
            plan.start_date, plan.frequency, end, timeline.end
        ):
            if due < start:
                continue
            seen.add(due)
            items.append(_calendar_item(plan, due, records.get(due), today, timeline))
        for due, record in records.items():
            if start <= due <= end and due not in seen:
                items.append(_calendar_item(plan, due, record, today, timeline))
    items.sort(key=lambda item: (item.due_date, item.plan_name.lower(), item.plan_id))
    return items


def _calendar_item(
    plan: PaymentPlan,
    due: date,
    record: PlanPayment | None,
    today: date,
    timeline: Timeline,
) -> CalendarItem:
    status: Literal["paid", "skipped", "overdue", "upcoming"]
    if record is not None and record.status == "paid":
        status = "paid"
    elif record is not None:
        status = "skipped"
    else:
        status = "overdue" if due < today else "upcoming"
    amount = (
        record.amount_cents
        if record and record.amount_cents
        else timeline.amount_for(due)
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


def _check_due_date(
    db: Session, plan: PaymentPlan, due_date: date, timeline: Timeline
) -> None:
    if not schedule.is_occurrence(
        plan.start_date, plan.frequency, due_date, timeline.end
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
    timeline = _timeline_for(db, plan, today)
    _check_due_date(db, plan, payload.due_date, timeline)
    amount = (
        payload.amount_cents
        if payload.amount_cents is not None
        else timeline.amount_for(payload.due_date)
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


def skip_due_date(
    db: Session, plan: PaymentPlan, due_date: date, today: date
) -> PlanPayment:
    _check_due_date(db, plan, due_date, _timeline_for(db, plan, today))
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
