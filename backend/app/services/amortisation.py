# backend/app/services/amortisation.py
"""Loan maths for debt plans (D20). Pure functions: no database, no clock.

The model, in plain words:

* Interest compounds monthly: the monthly rate is the annual rate divided by 12.
* Each due date is one period. The interest for a period is the balance at the
  start of it times the monthly rate in force on its due date, rounded to whole
  cents (half up). The payment first covers that interest; what is left reduces
  the balance. A payment smaller than the interest makes the balance grow.
* Rates are whole basis points (1175 means 11.75%), so no float ever appears.
* Fees are ignored, and a real lender charging daily interest will differ by a
  few rand. The assumptions are shown wherever a result is.

The schedule is built by walking the periods from the first due date, using what
actually happened (paid amounts, skips) where it is known and the planned
instalment everywhere else. Nothing is stored: given the same inputs the same
rows come out every time (D19).
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Literal

from app.services import schedule

InstalmentMode = Literal["keep_end_date", "keep_instalment"]
RowStatus = Literal["paid", "skipped", "overdue", "scheduled"]

# A hundred years of months. Stops a loan that can never be repaid (an
# instalment below the interest) from producing rows forever.
MAX_ROWS = 1200

# A balance this many times the original loan is never coming back down, and the
# numbers would soon be too big for Decimal. The schedule stops there.
RUNAWAY_MULTIPLE = 100

# Per month of term, how many cents of leftover rounding the last payment absorbs.
ROUNDING_TOLERANCE_CENTS = 10

_MONTHS_AND_BASIS_POINTS = Decimal(12 * 10_000)


@dataclass(frozen=True)
class RateChange:
    """From `effective`, the annual rate is `rate_bp` basis points."""

    effective: date
    rate_bp: int


@dataclass(frozen=True)
class Actual:
    """What really happened on one due date. A skip is a payment of zero."""

    status: Literal["paid", "skipped"]
    amount_cents: int = 0


@dataclass(frozen=True)
class Row:
    number: int  # 1 for the first due date
    due_date: date
    rate_bp: int
    opening_cents: int
    interest_cents: int
    scheduled_cents: int  # what the plan asks for on this date
    payment_cents: int  # what was (or, for a scheduled row, will be) applied
    principal_cents: int  # payment minus interest; negative if the balance grew
    closing_cents: int
    status: RowStatus
    extra_cents: int = 0  # extra paid on top of the instalment (projections only)


@dataclass(frozen=True)
class Summary:
    balance_cents: int  # as of the last row that has happened (or been missed)
    interest_so_far_cents: int
    interest_to_come_cents: int
    principal_repaid_cents: int
    payoff_date: date | None  # None if the loan is never repaid within MAX_ROWS
    instalment_cents: int  # the next scheduled payment, 0 once repaid
    payments_remaining: int


def _round_cents(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _interest(balance_cents: int, rate_bp: int) -> int:
    if balance_cents <= 0:
        return 0
    return _round_cents(
        Decimal(balance_cents) * Decimal(rate_bp) / _MONTHS_AND_BASIS_POINTS
    )


def monthly_instalment(principal_cents: int, rate_bp: int, months: int) -> int:
    """The level monthly payment that repays `principal_cents` in `months`.

    R1,000,000 at 11.75% over 240 months is R10,837.07 (a test vector in D20).
    """
    if principal_cents <= 0:
        raise ValueError("principal must be greater than zero")
    if months < 1:
        raise ValueError("months must be at least 1")
    if rate_bp < 0:
        raise ValueError("rate can't be negative")
    if rate_bp == 0:
        return _round_cents(Decimal(principal_cents) / months)
    with localcontext() as context:
        context.prec = 60  # plenty, so the power below can't lose a cent
        rate = Decimal(rate_bp) / _MONTHS_AND_BASIS_POINTS
        factor = rate / (1 - (1 + rate) ** -months)
        return _round_cents(Decimal(principal_cents) * factor)


def build_schedule(
    *,
    principal_cents: int,
    rate_bp: int,
    term_months: int,
    start_date: date,
    mode: InstalmentMode = "keep_end_date",
    rate_changes: Sequence[RateChange] = (),
    actuals: Mapping[date, Actual] | None = None,
    extras: Mapping[date, int] | None = None,
    recalculate_after: Collection[date] = (),
    today: date,
) -> list[Row]:
    """Every period of the loan, from the first due date until the balance is zero.

    `keep_end_date`: when the rate changes the instalment is recalculated from the
    balance at that point so the loan still ends on the planned last date.
    `keep_instalment`: the instalment never changes, so the loan ends sooner or later.

    `extras` and `recalculate_after` are for "what if" projections. An extra is
    paid on top of the instalment on a still-scheduled due date (never on one that
    was paid, skipped or missed). After a due date in `recalculate_after` the
    instalment is worked out again from the new balance and the remaining months,
    which turns a lump sum into a lower instalment instead of an earlier finish.

    A due date with no record is *overdue* if it is before `today` (nothing was
    paid, so interest keeps adding up) and *scheduled* otherwise. The loan can run
    past `term_months` if payments were missed, and ends early if extra was paid.
    """
    if principal_cents <= 0:
        raise ValueError("principal must be greater than zero")
    if term_months < 1:
        raise ValueError("term must be at least 1 month")

    actuals = actuals or {}
    extras = extras or {}
    changes = sorted(rate_changes, key=lambda change: change.effective)

    def rate_at(due: date) -> int:
        rate = rate_bp
        for change in changes:
            if change.effective <= due:
                rate = change.rate_bp
        return rate

    rows: list[Row] = []
    opening = principal_cents
    previous_rate = rate_at(start_date)
    instalment = monthly_instalment(principal_cents, previous_rate, term_months)

    for index in range(MAX_ROWS):
        due = schedule.nth_occurrence(start_date, "monthly", index)
        rate = rate_at(due)
        if (
            mode == "keep_end_date"
            and index > 0
            and rate != previous_rate
            and index < term_months
        ):
            instalment = monthly_instalment(opening, rate, term_months - index)
        previous_rate = rate

        interest = _interest(opening, rate)
        owed = opening + interest
        # Rounding each month can leave a few cents over at the end. When what is
        # owed is within a small tolerance of one instalment, that payment clears
        # it, so the loan doesn't end with a payment of 3 cents (D20). A real
        # shortfall (a skipped or short month) is far bigger and is not absorbed:
        # the loan simply runs a month longer.
        absorbs_rounding = owed - instalment <= ROUNDING_TOLERANCE_CENTS * term_months
        scheduled = owed if absorbs_rounding else min(instalment, owed)

        actual = actuals.get(due)
        status: RowStatus
        extra = 0
        if actual is None:
            if due < today:
                status, payment = "overdue", 0
            else:
                status = "scheduled"
                payment = min(scheduled + extras.get(due, 0), owed)
                extra = max(0, payment - scheduled)
        elif actual.status == "skipped":
            status, payment = "skipped", 0
        else:
            status, payment = "paid", min(actual.amount_cents, owed)

        closing = owed - payment
        rows.append(
            Row(
                number=index + 1,
                due_date=due,
                rate_bp=rate,
                opening_cents=opening,
                interest_cents=interest,
                scheduled_cents=scheduled,
                payment_cents=payment,
                principal_cents=payment - interest,
                closing_cents=closing,
                status=status,
                extra_cents=extra,
            )
        )
        opening = closing
        if due in recalculate_after and closing > 0 and index + 1 < term_months:
            next_due = schedule.nth_occurrence(start_date, "monthly", index + 1)
            instalment = monthly_instalment(
                closing, rate_at(next_due), term_months - index - 1
            )
        if closing == 0 or closing > principal_cents * RUNAWAY_MULTIPLE:
            break

    return rows


def summarise(rows: Sequence[Row], principal_cents: int) -> Summary:
    """The headline numbers for a built schedule."""
    happened = [row for row in rows if row.status != "scheduled"]
    ahead = [row for row in rows if row.status == "scheduled"]
    balance = happened[-1].closing_cents if happened else principal_cents
    repaid = bool(rows) and rows[-1].closing_cents == 0
    return Summary(
        balance_cents=balance,
        interest_so_far_cents=sum(row.interest_cents for row in happened),
        interest_to_come_cents=sum(row.interest_cents for row in ahead),
        principal_repaid_cents=principal_cents - balance,
        payoff_date=rows[-1].due_date if repaid else None,
        instalment_cents=ahead[0].scheduled_cents if ahead else 0,
        payments_remaining=len(ahead),
    )
