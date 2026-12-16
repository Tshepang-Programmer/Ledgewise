# backend/app/routers/payment_plans.py
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user, get_today
from app.models.payment_plan import DebtRateChange, PaymentPlan, PlanPayment
from app.models.user import User
from app.schemas.payment_plan import (
    AmortisationRead,
    CalendarItem,
    DebtPlanCreate,
    DebtPreview,
    DebtUpdate,
    ExtraPaymentProjection,
    PaymentRead,
    PayRequest,
    PlanCreate,
    PlanRead,
    PlanUpdate,
    PriceProjection,
    RateChangeCreate,
    RateChangeRead,
    RateProjection,
    SkipRequest,
    UpcomingItem,
)
from app.schemas.transaction import MAX_AMOUNT_CENTS
from app.services import payment_plans as plan_service

router = APIRouter(prefix="/payment-plans", tags=["payment plans"])


def get_owned_plan(db: Session, user: User, plan_id: int) -> PaymentPlan:
    """The plan if it is the user's own; otherwise 404 (D7)."""
    plan = plan_service.get_plan(db, user.id, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Payment plan not found")
    return plan


def _rule_error(exc: plan_service.PlanRuleError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.get("", response_model=list[PlanRead])
def list_plans(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> list[PlanRead]:
    return plan_service.plan_reads(db, current_user.id, today)


@router.post("", response_model=PlanRead, status_code=201)
def create_plan(
    payload: PlanCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> PlanRead:
    try:
        plan = plan_service.create_plan(db, current_user.id, payload)
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None
    db.commit()
    db.refresh(plan)
    return plan_service.plan_read(db, plan, today)


@router.post("/debts", response_model=PlanRead, status_code=201)
def create_debt_plan(
    payload: DebtPlanCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> PlanRead:
    try:
        plan = plan_service.create_debt_plan(db, current_user.id, payload)
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None
    db.commit()
    db.refresh(plan)
    return plan_service.plan_read(db, plan, today)


# Also declared before "/{plan_id}".
@router.get("/debt-preview", response_model=DebtPreview)
def debt_preview(
    principal_cents: Annotated[int, Query(gt=0, le=MAX_AMOUNT_CENTS)],
    rate_bp: Annotated[int, Query(ge=0, le=10_000)],
    term_months: Annotated[int, Query(ge=1, le=600)],
    current_user: User = Depends(get_current_user),
) -> DebtPreview:
    return plan_service.preview_debt(principal_cents, rate_bp, term_months)


# Declared before "/{plan_id}" so "upcoming" isn't read as a plan id.
@router.get("/upcoming", response_model=list[UpcomingItem])
def upcoming(
    days: Annotated[int, Query(ge=0, le=365)] = 30,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> list[UpcomingItem]:
    return plan_service.upcoming_items(db, current_user.id, today, days)


# Also declared before "/{plan_id}".
@router.get("/calendar", response_model=list[CalendarItem])
def calendar(
    date_from: Annotated[date, Query(alias="from")],
    date_to: Annotated[date, Query(alias="to")],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> list[CalendarItem]:
    if date_to < date_from:
        raise HTTPException(status_code=422, detail="'to' can't be before 'from'")
    if (date_to - date_from).days > plan_service.MAX_CALENDAR_DAYS:
        raise HTTPException(
            status_code=422,
            detail=f"Ask for at most {plan_service.MAX_CALENDAR_DAYS} days at a time",
        )
    return plan_service.calendar_items(db, current_user.id, today, date_from, date_to)


@router.get("/{plan_id}", response_model=PlanRead)
def read_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> PlanRead:
    plan = get_owned_plan(db, current_user, plan_id)
    return plan_service.plan_read(db, plan, today)


@router.patch("/{plan_id}", response_model=PlanRead)
def update_plan(
    plan_id: int,
    payload: PlanUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> PlanRead:
    plan = get_owned_plan(db, current_user, plan_id)
    try:
        plan_service.update_plan(db, plan, payload)
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None
    db.commit()
    db.refresh(plan)
    return plan_service.plan_read(db, plan, today)


@router.delete("/{plan_id}", status_code=204)
def delete_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    plan = get_owned_plan(db, current_user, plan_id)
    plan_service.delete_plan(db, plan)
    db.commit()


@router.get("/{plan_id}/payments", response_model=list[PaymentRead])
def list_payments(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PlanPayment]:
    plan = get_owned_plan(db, current_user, plan_id)
    return plan_service.list_payments(db, plan)


@router.post("/{plan_id}/payments", response_model=PaymentRead, status_code=201)
def pay(
    plan_id: int,
    payload: PayRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> PlanPayment:
    plan = get_owned_plan(db, current_user, plan_id)
    try:
        payment = plan_service.pay_due_date(db, plan, payload, today)
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None
    db.commit()
    db.refresh(payment)
    return payment


@router.post("/{plan_id}/skips", response_model=PaymentRead, status_code=201)
def skip(
    plan_id: int,
    payload: SkipRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> PlanPayment:
    plan = get_owned_plan(db, current_user, plan_id)
    try:
        payment = plan_service.skip_due_date(db, plan, payload.due_date, today)
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None
    db.commit()
    db.refresh(payment)
    return payment


@router.delete("/{plan_id}/skips/{due_date}", status_code=204)
def undo_skip(
    plan_id: int,
    due_date: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    plan = get_owned_plan(db, current_user, plan_id)
    try:
        plan_service.undo_skip(db, plan, due_date)
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None
    db.commit()


@router.patch("/{plan_id}/debt", response_model=PlanRead)
def update_debt(
    plan_id: int,
    payload: DebtUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> PlanRead:
    plan = get_owned_plan(db, current_user, plan_id)
    try:
        plan_service.update_debt(db, plan, payload)
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None
    db.commit()
    db.refresh(plan)
    return plan_service.plan_read(db, plan, today)


@router.get("/{plan_id}/amortisation", response_model=AmortisationRead)
def amortisation(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> AmortisationRead:
    plan = get_owned_plan(db, current_user, plan_id)
    try:
        return plan_service.amortisation_for(db, plan, today)
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None


@router.get(
    "/{plan_id}/projections/extra-payment", response_model=ExtraPaymentProjection
)
def project_extra_payment(
    plan_id: int,
    extra_cents: Annotated[int, Query(gt=0, le=MAX_AMOUNT_CENTS)],
    kind: Annotated[Literal["once", "monthly"], Query()] = "once",
    from_date: Annotated[date | None, Query()] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> ExtraPaymentProjection:
    plan = get_owned_plan(db, current_user, plan_id)
    try:
        return plan_service.project_extra_payment(
            db, plan, today, extra_cents=extra_cents, kind=kind, from_date=from_date
        )
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None


@router.get("/{plan_id}/projections/price", response_model=PriceProjection)
def project_price(
    plan_id: int,
    new_amount_cents: Annotated[int, Query(gt=0, le=MAX_AMOUNT_CENTS)],
    from_date: Annotated[date | None, Query()] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> PriceProjection:
    plan = get_owned_plan(db, current_user, plan_id)
    try:
        return plan_service.project_price(
            db, plan, today, new_amount_cents=new_amount_cents, from_date=from_date
        )
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None


@router.get("/{plan_id}/projections/rate", response_model=RateProjection)
def project_rate(
    plan_id: int,
    rate_bp: Annotated[int, Query(ge=0, le=10_000)],
    from_date: Annotated[date, Query()],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    today: date = Depends(get_today),
) -> RateProjection:
    plan = get_owned_plan(db, current_user, plan_id)
    try:
        return plan_service.project_rate(
            db, plan, today, rate_bp=rate_bp, from_date=from_date
        )
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None


@router.get("/{plan_id}/rate-changes", response_model=list[RateChangeRead])
def list_rate_changes(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DebtRateChange]:
    plan = get_owned_plan(db, current_user, plan_id)
    return plan_service.list_rate_changes(db, plan)


@router.post("/{plan_id}/rate-changes", response_model=RateChangeRead, status_code=201)
def add_rate_change(
    plan_id: int,
    payload: RateChangeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DebtRateChange:
    plan = get_owned_plan(db, current_user, plan_id)
    try:
        change = plan_service.add_rate_change(db, plan, payload)
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None
    db.commit()
    db.refresh(change)
    return change


@router.delete("/{plan_id}/rate-changes/{change_id}", status_code=204)
def delete_rate_change(
    plan_id: int,
    change_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    plan = get_owned_plan(db, current_user, plan_id)
    try:
        plan_service.delete_rate_change(db, plan, change_id)
    except plan_service.PlanRuleError as exc:
        raise _rule_error(exc) from None
    db.commit()
