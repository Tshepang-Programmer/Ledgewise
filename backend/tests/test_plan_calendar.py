# backend/tests/test_plan_calendar.py
"""The calendar endpoint. "Today" is 15 Dec 2026 (see conftest)."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

PASSWORD = "longenough"


def auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    response = client.post(
        "/auth/login", data={"username": email, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_category(client: TestClient, headers: dict[str, str]) -> int:
    return client.post(
        "/categories",
        headers=headers,
        json={"name": "Flat costs", "classification": "expense"},
    ).json()["id"]


def make_plan(
    client: TestClient, headers: dict[str, str], category_id: int, **overrides
) -> dict:
    body = {
        "name": "Rent",
        "category_id": category_id,
        "amount_cents": 850000,
        "frequency": "monthly",
        "start_date": "2026-10-01",
        **overrides,
    }
    response = client.post("/payment-plans", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def calendar(client: TestClient, headers: dict[str, str], start: str, end: str):
    return client.get(
        "/payment-plans/calendar", headers=headers, params={"from": start, "to": end}
    )


def test_calendar_needs_login(client: TestClient) -> None:
    response = client.get("/payment-plans/calendar?from=2026-12-01&to=2026-12-31")

    assert response.status_code == 401


def test_it_shows_every_status_in_one_range(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    client.post(
        f"/payment-plans/{plan['id']}/payments",
        headers=headers,
        json={
            "due_date": "2026-10-01",
            "amount_cents": 860000,
            "paid_on": "2026-10-03",
        },
    )
    client.post(
        f"/payment-plans/{plan['id']}/skips",
        headers=headers,
        json={"due_date": "2026-11-01"},
    )

    items = calendar(client, headers, "2026-10-01", "2027-01-31").json()

    assert [(i["due_date"], i["status"]) for i in items] == [
        ("2026-10-01", "paid"),
        ("2026-11-01", "skipped"),
        ("2026-12-01", "overdue"),
        ("2027-01-01", "upcoming"),
    ]


def test_a_paid_item_shows_what_was_actually_paid(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    client.post(
        f"/payment-plans/{plan['id']}/payments",
        headers=headers,
        json={
            "due_date": "2026-10-01",
            "amount_cents": 860050,
            "paid_on": "2026-10-03",
        },
    )

    (item,) = calendar(client, headers, "2026-10-01", "2026-10-31").json()

    assert item["amount_cents"] == 860050
    assert item["paid_on"] == "2026-10-03"


def test_an_unpaid_item_shows_the_planned_amount_and_no_paid_date(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_plan(client, headers, create_category(client, headers))

    (item,) = calendar(client, headers, "2027-01-01", "2027-01-31").json()

    assert item["amount_cents"] == 850000
    assert item["paid_on"] is None


def test_only_dates_inside_the_range_are_returned(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_plan(client, headers, create_category(client, headers), frequency="weekly")

    items = calendar(client, headers, "2026-12-07", "2026-12-20").json()

    assert [i["due_date"] for i in items] == ["2026-12-10", "2026-12-17"]  # Thursdays


def test_the_range_includes_both_end_days(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_plan(client, headers, create_category(client, headers))

    items = calendar(client, headers, "2026-12-01", "2026-12-01").json()

    assert [i["due_date"] for i in items] == ["2026-12-01"]


def test_nothing_after_the_end_date(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_plan(client, headers, create_category(client, headers), end_date="2026-11-15")

    items = calendar(client, headers, "2026-10-01", "2027-03-31").json()

    assert [i["due_date"] for i in items] == ["2026-10-01", "2026-11-01"]


def test_sorted_by_date_then_name(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    make_plan(client, headers, category_id, name="Zip", start_date="2026-12-20")
    make_plan(client, headers, category_id, name="Alpha", start_date="2026-12-20")

    items = calendar(client, headers, "2026-12-01", "2026-12-31").json()

    assert [i["plan_name"] for i in items] == ["Alpha", "Zip"]


def test_a_payment_that_no_longer_fits_the_plan_is_still_shown(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    client.post(
        f"/payment-plans/{plan['id']}/payments",
        headers=headers,
        json={"due_date": "2026-10-01"},
    )
    # Moving the plan to the 15th means 1 Oct is no longer one of its dates.
    client.patch(
        f"/payment-plans/{plan['id']}",
        headers=headers,
        json={"start_date": "2026-10-15"},
    )

    items = calendar(client, headers, "2026-10-01", "2026-10-31").json()

    assert [(i["due_date"], i["status"]) for i in items] == [
        ("2026-10-01", "paid"),
        ("2026-10-15", "overdue"),
    ]


def test_only_your_own_plans_appear(client: TestClient, today: date) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    make_plan(client, alice, create_category(client, alice))

    assert calendar(client, bob, "2026-10-01", "2027-03-31").json() == []


@pytest.mark.parametrize(
    "params",
    [
        {"from": "2026-12-31", "to": "2026-12-01"},  # backwards
        {"from": "2026-01-01", "to": "2027-12-31"},  # more than 400 days
        {"from": "soon", "to": "2026-12-01"},
        {"from": "2026-12-01"},  # missing "to"
    ],
)
def test_bad_ranges_are_rejected(client: TestClient, today: date, params: dict) -> None:
    headers = auth_headers(client, "alice@example.com")

    response = client.get("/payment-plans/calendar", headers=headers, params=params)

    assert response.status_code == 422


def test_a_year_view_is_allowed(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_plan(client, headers, create_category(client, headers))

    items = calendar(client, headers, "2026-01-01", "2026-12-31").json()

    assert len(items) == 3  # Oct, Nov, Dec: the plan starts in October
