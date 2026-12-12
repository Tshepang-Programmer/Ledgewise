# backend/tests/test_schedule.py
from datetime import date

import pytest

from app.services.schedule import (
    is_occurrence,
    nth_occurrence,
    occurrences,
    today_in_south_africa,
)


def test_weekly_every_seven_days() -> None:
    result = occurrences(date(2026, 12, 1), "weekly", until=date(2026, 12, 22))

    assert result == [
        date(2026, 12, 1),
        date(2026, 12, 8),
        date(2026, 12, 15),
        date(2026, 12, 22),
    ]


def test_fortnightly_every_fourteen_days() -> None:
    result = occurrences(date(2026, 12, 1), "fortnightly", until=date(2027, 1, 12))

    assert result == [
        date(2026, 12, 1),
        date(2026, 12, 15),
        date(2026, 12, 29),
        date(2027, 1, 12),
    ]


def test_monthly_keeps_the_day() -> None:
    result = occurrences(date(2026, 1, 15), "monthly", until=date(2026, 4, 30))

    assert result == [
        date(2026, 1, 15),
        date(2026, 2, 15),
        date(2026, 3, 15),
        date(2026, 4, 15),
    ]


def test_monthly_on_the_31st_uses_the_last_day_of_short_months() -> None:
    result = occurrences(date(2026, 1, 31), "monthly", until=date(2026, 6, 30))

    assert result == [
        date(2026, 1, 31),
        date(2026, 2, 28),
        date(
            2026, 3, 31
        ),  # back to the 31st: worked out from the start, not from Feb 28
        date(2026, 4, 30),
        date(2026, 5, 31),
        date(2026, 6, 30),
    ]


def test_monthly_on_the_29th_in_a_leap_year() -> None:
    assert nth_occurrence(date(2028, 1, 29), "monthly", 1) == date(2028, 2, 29)
    assert nth_occurrence(date(2027, 1, 29), "monthly", 1) == date(2027, 2, 28)


def test_quarterly_steps_three_months() -> None:
    result = occurrences(date(2026, 11, 30), "quarterly", until=date(2027, 12, 31))

    assert result == [
        date(2026, 11, 30),
        date(2027, 2, 28),
        date(2027, 5, 30),
        date(2027, 8, 30),
        date(2027, 11, 30),
    ]


def test_yearly_steps_twelve_months() -> None:
    result = occurrences(date(2026, 3, 10), "yearly", until=date(2029, 3, 10))

    assert result == [
        date(2026, 3, 10),
        date(2027, 3, 10),
        date(2028, 3, 10),
        date(2029, 3, 10),
    ]


def test_yearly_on_29_february() -> None:
    assert nth_occurrence(date(2028, 2, 29), "yearly", 1) == date(2029, 2, 28)
    assert nth_occurrence(date(2028, 2, 29), "yearly", 4) == date(2032, 2, 29)


def test_month_arithmetic_crosses_the_year_end() -> None:
    assert nth_occurrence(date(2026, 11, 15), "monthly", 2) == date(2027, 1, 15)
    assert nth_occurrence(date(2026, 12, 15), "monthly", 1) == date(2027, 1, 15)


def test_the_end_date_is_included_and_nothing_after_it() -> None:
    result = occurrences(
        date(2026, 1, 15), "monthly", until=date(2030, 1, 1), end=date(2026, 3, 15)
    )

    assert result == [date(2026, 1, 15), date(2026, 2, 15), date(2026, 3, 15)]


def test_until_before_the_start_gives_nothing() -> None:
    assert occurrences(date(2026, 6, 1), "monthly", until=date(2026, 5, 31)) == []


def test_the_start_date_itself_is_the_first_occurrence() -> None:
    assert occurrences(date(2026, 6, 1), "weekly", until=date(2026, 6, 1)) == [
        date(2026, 6, 1)
    ]


@pytest.mark.parametrize(
    ("frequency", "due", "expected"),
    [
        ("weekly", date(2026, 12, 15), True),
        ("weekly", date(2026, 12, 16), False),
        ("weekly", date(2026, 11, 24), False),  # before the start
        ("fortnightly", date(2026, 12, 15), True),
        ("fortnightly", date(2026, 12, 8), False),
        ("monthly", date(2027, 1, 1), True),
        ("monthly", date(2027, 1, 2), False),
        ("quarterly", date(2027, 3, 1), True),
        ("quarterly", date(2027, 2, 1), False),
        ("yearly", date(2027, 12, 1), True),
        ("yearly", date(2027, 6, 1), False),
    ],
)
def test_is_occurrence(frequency: str, due: date, expected: bool) -> None:
    assert is_occurrence(date(2026, 12, 1), frequency, due) is expected


def test_is_occurrence_respects_the_end_date() -> None:
    start = date(2026, 1, 1)

    assert is_occurrence(start, "monthly", date(2026, 3, 1), end=date(2026, 3, 1))
    assert not is_occurrence(start, "monthly", date(2026, 4, 1), end=date(2026, 3, 1))


def test_is_occurrence_on_a_clamped_month_end() -> None:
    start = date(2026, 1, 31)

    assert is_occurrence(start, "monthly", date(2026, 2, 28))
    assert not is_occurrence(start, "monthly", date(2026, 2, 27))
    assert is_occurrence(start, "monthly", date(2026, 3, 31))
    assert not is_occurrence(start, "monthly", date(2026, 3, 28))


def test_today_in_south_africa_is_a_date() -> None:
    assert isinstance(today_in_south_africa(), date)
