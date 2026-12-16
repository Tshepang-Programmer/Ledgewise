# backend/tests/test_amortisation.py
"""Loan maths. All pure, so no database or client is needed."""

from datetime import date

import pytest

from app.services.amortisation import (
    MAX_ROWS,
    Actual,
    RateChange,
    build_schedule,
    monthly_instalment,
    summarise,
)

START = date(2027, 1, 1)
BEFORE = date(2026, 12, 15)  # "today" when nothing has happened yet


def schedule_for(**overrides):
    params = {
        "principal_cents": 10_000_000,  # R100 000
        "rate_bp": 1200,
        "term_months": 12,
        "start_date": START,
        "today": BEFORE,
    }
    return build_schedule(**{**params, **overrides})


# --- the instalment formula ------------------------------------------------


def test_home_loan_test_vector() -> None:
    # R1 000 000 at 11.75% over 240 months (D20)
    assert monthly_instalment(100_000_000, 1175, 240) == 1_083_707


def test_short_loan_test_vector() -> None:
    # R100 000 at 12% over 12 months (D20)
    assert monthly_instalment(10_000_000, 1200, 12) == 888_488


def test_a_zero_rate_loan_just_divides() -> None:
    assert monthly_instalment(120_000, 0, 12) == 10_000


def test_a_zero_rate_instalment_rounds_to_the_cent() -> None:
    assert monthly_instalment(10_000, 0, 3) == 3_333


def test_a_one_month_loan_repays_everything_plus_one_months_interest() -> None:
    assert monthly_instalment(100_000, 1200, 1) == 101_000


@pytest.mark.parametrize(
    ("principal", "rate", "months"),
    [(0, 1200, 12), (-1, 1200, 12), (100_000, 1200, 0), (100_000, -1, 12)],
)
def test_bad_inputs_are_refused(principal: int, rate: int, months: int) -> None:
    with pytest.raises(ValueError):
        monthly_instalment(principal, rate, months)


# --- a loan paid exactly as planned ----------------------------------------


def test_the_short_loan_has_twelve_rows_and_ends_at_zero() -> None:
    rows = schedule_for()

    assert len(rows) == 12
    assert rows[-1].closing_cents == 0
    assert all(row.status == "scheduled" for row in rows)


def test_first_month_interest_is_one_percent_of_the_balance() -> None:
    first = schedule_for()[0]

    assert first.interest_cents == 100_000  # R1 000 on R100 000 at 12% / 12
    assert first.principal_cents == 788_488
    assert first.closing_cents == 10_000_000 - 788_488


def test_every_row_starts_where_the_last_one_ended() -> None:
    rows = schedule_for(principal_cents=100_000_000, rate_bp=1175, term_months=240)

    for before, after in zip(rows, rows[1:], strict=False):
        assert after.opening_cents == before.closing_cents


def test_the_home_loan_runs_240_months_and_the_last_payment_absorbs_rounding() -> None:
    rows = schedule_for(principal_cents=100_000_000, rate_bp=1175, term_months=240)

    assert len(rows) == 240
    assert rows[-1].closing_cents == 0
    assert rows[0].interest_cents == 979_167  # 100 000 000 x 0.1175 / 12, rounded
    # The last instalment differs from the others by only a few rand at most.
    assert abs(rows[-1].payment_cents - rows[0].payment_cents) < 10_000


def test_principal_repaid_adds_back_up_to_the_loan() -> None:
    rows = schedule_for()

    assert sum(row.principal_cents for row in rows) == 10_000_000


def test_a_zero_rate_loan_has_no_interest() -> None:
    rows = schedule_for(rate_bp=0)

    assert sum(row.interest_cents for row in rows) == 0
    assert rows[-1].closing_cents == 0


def test_due_dates_follow_the_month_end_rule() -> None:
    rows = schedule_for(start_date=date(2027, 1, 31), term_months=4)

    assert [row.due_date for row in rows] == [
        date(2027, 1, 31),
        date(2027, 2, 28),
        date(2027, 3, 31),
        date(2027, 4, 30),
    ]


# --- what happened versus what is planned ----------------------------------


def test_a_payment_of_exactly_the_planned_amount_changes_nothing() -> None:
    planned = schedule_for()
    actuals = {START: Actual("paid", planned[0].scheduled_cents)}

    rows = schedule_for(actuals=actuals, today=date(2027, 1, 20))

    assert rows[0].status == "paid"
    assert [row.closing_cents for row in rows] == [row.closing_cents for row in planned]


def test_paying_extra_shortens_the_loan() -> None:
    actuals = {START: Actual("paid", 3_000_000)}

    rows = schedule_for(actuals=actuals, today=date(2027, 1, 20))

    assert len(rows) < 12
    assert rows[-1].closing_cents == 0
    assert rows[0].closing_cents == 10_000_000 + 100_000 - 3_000_000


def test_paying_more_than_is_owed_stops_at_zero() -> None:
    actuals = {START: Actual("paid", 999_999_999)}

    rows = schedule_for(actuals=actuals, today=date(2027, 1, 20))

    assert len(rows) == 1
    assert rows[0].payment_cents == 10_100_000  # the balance plus that month's interest
    assert rows[0].closing_cents == 0


def test_paying_less_makes_the_loan_run_past_its_term() -> None:
    actuals = {START: Actual("paid", 500_000)}

    rows = schedule_for(actuals=actuals, today=date(2027, 1, 20))

    assert len(rows) == 13
    assert rows[-1].closing_cents == 0


def test_a_payment_below_the_interest_makes_the_balance_grow() -> None:
    actuals = {START: Actual("paid", 50_000)}  # interest is 100 000

    row = schedule_for(actuals=actuals, today=date(2027, 1, 20))[0]

    assert row.principal_cents == -50_000
    assert row.closing_cents == 10_050_000


def test_a_skipped_month_adds_interest_and_pushes_the_end_out() -> None:
    actuals = {START: Actual("skipped")}

    rows = schedule_for(actuals=actuals, today=date(2027, 1, 20))

    assert rows[0].status == "skipped"
    assert rows[0].payment_cents == 0
    assert rows[0].closing_cents == 10_100_000
    # One extra payment is needed afterwards, and the skipped month is a row too.
    assert len(rows) == 14
    assert rows[-1].closing_cents == 0


def test_a_missed_due_date_is_overdue_and_adds_interest() -> None:
    rows = schedule_for(today=date(2027, 1, 20))

    assert rows[0].status == "overdue"
    assert rows[0].payment_cents == 0
    assert rows[0].closing_cents == 10_100_000
    assert rows[1].status == "scheduled"


def test_a_date_that_is_due_today_is_not_yet_overdue() -> None:
    rows = schedule_for(today=START)

    assert rows[0].status == "scheduled"


def test_the_row_remembers_what_was_planned_even_when_the_payment_differs() -> None:
    planned = schedule_for()[0].scheduled_cents
    actuals = {START: Actual("paid", 123_456)}

    row = schedule_for(actuals=actuals, today=date(2027, 1, 20))[0]

    assert row.scheduled_cents == planned
    assert row.payment_cents == 123_456


# --- rate changes ----------------------------------------------------------

CHANGE = date(2027, 7, 1)


def test_a_rate_rise_with_keep_end_date_raises_the_instalment_but_ends_on_time() -> (
    None
):
    rows = schedule_for(rate_changes=[RateChange(CHANGE, 1800)])

    july = next(row for row in rows if row.due_date == CHANGE)
    june = rows[5]
    assert july.rate_bp == 1800
    assert july.scheduled_cents == monthly_instalment(july.opening_cents, 1800, 6)
    assert july.scheduled_cents > june.scheduled_cents
    assert len(rows) == 12
    assert rows[-1].closing_cents == 0


def test_a_rate_fall_with_keep_end_date_lowers_the_instalment() -> None:
    rows = schedule_for(rate_changes=[RateChange(CHANGE, 600)])

    assert rows[6].scheduled_cents < rows[5].scheduled_cents
    assert len(rows) == 12


def test_a_rate_rise_with_keep_instalment_makes_the_loan_longer() -> None:
    rows = schedule_for(mode="keep_instalment", rate_changes=[RateChange(CHANGE, 3600)])

    assert rows[6].scheduled_cents == rows[5].scheduled_cents
    assert len(rows) > 12
    assert rows[-1].closing_cents == 0


def test_a_rate_fall_with_keep_instalment_makes_the_loan_shorter() -> None:
    # A five-year loan, rate falls to nothing after a year: the same instalment
    # clears it months early.
    rows = schedule_for(
        term_months=60,
        mode="keep_instalment",
        rate_changes=[RateChange(date(2028, 1, 1), 0)],
    )

    assert len(rows) < 60
    assert rows[-1].closing_cents == 0


def test_the_new_rate_applies_from_its_effective_date_not_before() -> None:
    rows = schedule_for(rate_changes=[RateChange(CHANGE, 1800)])

    assert [row.rate_bp for row in rows[:6]] == [1200] * 6
    assert [row.rate_bp for row in rows[6:]] == [1800] * 6


def test_several_rate_changes_apply_in_date_order() -> None:
    changes = [RateChange(date(2027, 9, 1), 1500), RateChange(CHANGE, 1800)]

    rates = [row.rate_bp for row in schedule_for(rate_changes=changes)]

    assert rates == [1200] * 6 + [1800] * 2 + [1500] * 4


def test_both_modes_agree_when_no_rate_changes() -> None:
    kept_date = schedule_for(mode="keep_end_date")
    kept_instalment = schedule_for(mode="keep_instalment")

    assert [r.closing_cents for r in kept_date][:-1] == [
        r.closing_cents for r in kept_instalment
    ][:-1]


# --- a loan that can never be repaid ---------------------------------------


def test_an_instalment_below_the_interest_never_repays_and_the_schedule_stops() -> None:
    rows = schedule_for(
        mode="keep_instalment", rate_changes=[RateChange(CHANGE, 60_000)]
    )

    assert len(rows) < MAX_ROWS  # it stops once the balance has clearly run away
    assert rows[-1].closing_cents > 0
    assert summarise(rows, 10_000_000).payoff_date is None


# --- the summary -----------------------------------------------------------


def test_summary_of_a_loan_nobody_has_paid_yet() -> None:
    rows = schedule_for()

    summary = summarise(rows, 10_000_000)

    assert summary.balance_cents == 10_000_000
    assert summary.principal_repaid_cents == 0
    assert summary.interest_so_far_cents == 0
    assert summary.interest_to_come_cents == sum(row.interest_cents for row in rows)
    assert summary.payoff_date == date(2027, 12, 1)
    assert summary.instalment_cents == 888_488
    assert summary.payments_remaining == 12


def test_summary_after_two_payments() -> None:
    planned = schedule_for()
    actuals = {
        START: Actual("paid", planned[0].scheduled_cents),
        date(2027, 2, 1): Actual("paid", planned[1].scheduled_cents),
    }

    rows = schedule_for(actuals=actuals, today=date(2027, 2, 20))
    summary = summarise(rows, 10_000_000)

    assert summary.balance_cents == planned[1].closing_cents
    assert (
        summary.interest_so_far_cents
        == planned[0].interest_cents + planned[1].interest_cents
    )
    assert summary.principal_repaid_cents == 10_000_000 - planned[1].closing_cents
    assert summary.payments_remaining == 10
    assert summary.payoff_date == date(2027, 12, 1)


def test_summary_counts_a_missed_month_as_balance_not_repaid() -> None:
    rows = schedule_for(today=date(2027, 1, 20))

    summary = summarise(rows, 10_000_000)

    assert summary.balance_cents == 10_100_000  # a month's interest added, nothing paid
    assert summary.interest_so_far_cents == 100_000
    assert summary.principal_repaid_cents == -100_000


def test_summary_of_a_repaid_loan() -> None:
    actuals = {START: Actual("paid", 999_999_999)}

    rows = schedule_for(actuals=actuals, today=date(2027, 1, 20))
    summary = summarise(rows, 10_000_000)

    assert summary.balance_cents == 0
    assert summary.payoff_date == START
    assert summary.instalment_cents == 0
    assert summary.payments_remaining == 0


@pytest.mark.parametrize("kwargs", [{"principal_cents": 0}, {"term_months": 0}])
def test_building_a_schedule_with_bad_inputs_is_refused(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        schedule_for(**kwargs)


# --- "what if" extras ------------------------------------------------------


def test_a_lump_sum_shortens_the_loan_and_saves_interest() -> None:
    plain = schedule_for(term_months=60)
    with_extra = schedule_for(term_months=60, extras={date(2027, 6, 1): 2_000_000})

    assert len(with_extra) < len(plain)
    assert sum(r.interest_cents for r in with_extra) < sum(
        r.interest_cents for r in plain
    )
    row = next(r for r in with_extra if r.due_date == date(2027, 6, 1))
    assert row.extra_cents == 2_000_000
    assert row.payment_cents == row.scheduled_cents + 2_000_000


def test_a_lump_sum_with_recalculation_lowers_the_instalment_and_keeps_the_end() -> (
    None
):
    day = date(2027, 6, 1)
    plain = schedule_for(term_months=60)

    rows = schedule_for(
        term_months=60, extras={day: 2_000_000}, recalculate_after=[day]
    )

    assert len(rows) == 60
    assert rows[-1].closing_cents == 0
    after = next(r for r in rows if r.due_date == date(2027, 7, 1))
    before = next(r for r in plain if r.due_date == date(2027, 7, 1))
    assert after.scheduled_cents < before.scheduled_cents


def test_a_monthly_extra_ends_the_loan_earlier_still() -> None:
    every_month = {date(2027 + (m // 12), m % 12 + 1, 1): 100_000 for m in range(120)}
    plain = schedule_for(term_months=60)

    rows = schedule_for(term_months=60, extras=every_month)

    assert len(rows) < len(plain)
    assert rows[-1].closing_cents == 0


def test_extras_are_ignored_on_dates_that_already_happened() -> None:
    actuals = {START: Actual("paid", 888_488)}

    rows = schedule_for(
        actuals=actuals, extras={START: 500_000}, today=date(2027, 1, 20)
    )

    assert rows[0].status == "paid"
    assert rows[0].extra_cents == 0
    assert rows[0].payment_cents == 888_488


def test_an_extra_on_a_missed_date_is_ignored() -> None:
    rows = schedule_for(extras={START: 500_000}, today=date(2027, 1, 20))

    assert rows[0].status == "overdue"
    assert rows[0].extra_cents == 0


def test_an_extra_bigger_than_the_balance_stops_at_zero() -> None:
    rows = schedule_for(extras={START: 999_999_999})

    assert len(rows) == 1
    assert rows[0].closing_cents == 0
    assert rows[0].payment_cents == 10_100_000


def test_extras_leave_the_planned_instalment_unchanged() -> None:
    plain = schedule_for()[0]

    with_extra = schedule_for(extras={START: 500_000})[0]

    assert with_extra.scheduled_cents == plain.scheduled_cents
