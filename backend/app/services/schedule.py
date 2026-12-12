# backend/app/services/schedule.py
"""Due-date maths for payment plans (D19). Pure functions: no database, no clock.

A plan is a start date, a repeat pattern and an optional end date. Every due
date is worked out from the start date, never from the previous due date, so a
plan that starts on the 31st gives Jan 31, Feb 28, Mar 31 (not Mar 28).
"""

from calendar import monthrange
from datetime import date, datetime, timedelta, timezone
from typing import Literal

Frequency = Literal["weekly", "fortnightly", "monthly", "quarterly", "yearly"]

_STEP_DAYS: dict[str, int] = {"weekly": 7, "fortnightly": 14}
_STEP_MONTHS: dict[str, int] = {"monthly": 1, "quarterly": 3, "yearly": 12}

# A safety net so a mistake (say a start date in 1900) can't build a huge list.
MAX_OCCURRENCES = 5_000

# South Africa has no daylight saving, so a fixed offset is exact. This avoids
# needing the `tzdata` package on Windows.
SOUTH_AFRICA = timezone(timedelta(hours=2))


def today_in_south_africa() -> date:
    """Today for due dates is always Africa/Johannesburg, wherever the server runs."""
    return datetime.now(SOUTH_AFRICA).date()


def _add_months(anchor: date, months: int) -> date:
    year_offset, month_index = divmod(anchor.month - 1 + months, 12)
    year = anchor.year + year_offset
    month = month_index + 1
    # A short month uses its last day (the 31st becomes the 28th, 29th or 30th).
    return date(year, month, min(anchor.day, monthrange(year, month)[1]))


def nth_occurrence(start: date, frequency: str, n: int) -> date:
    """The n-th due date, counting the start date as number 0."""
    if frequency in _STEP_DAYS:
        return start + timedelta(days=_STEP_DAYS[frequency] * n)
    return _add_months(start, _STEP_MONTHS[frequency] * n)


def occurrences(
    start: date, frequency: str, until: date, end: date | None = None
) -> list[date]:
    """Every due date from the start up to `until`, and never after `end`."""
    last = until if end is None else min(until, end)
    found: list[date] = []
    while len(found) < MAX_OCCURRENCES:
        due = nth_occurrence(start, frequency, len(found))
        if due > last:
            break
        found.append(due)
    return found


def is_occurrence(
    start: date, frequency: str, due: date, end: date | None = None
) -> bool:
    """Is `due` one of the plan's due dates?"""
    if due < start or (end is not None and due > end):
        return False
    if frequency in _STEP_DAYS:
        return (due - start).days % _STEP_DAYS[frequency] == 0
    months = (due.year - start.year) * 12 + due.month - start.month
    step = _STEP_MONTHS[frequency]
    return months % step == 0 and _add_months(start, months) == due
