# backend/tests/test_plan_payments.py
"""Upcoming/overdue lists, paying and skipping. "Today" is 15 Dec 2026 (conftest)."""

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


def create_category(
    client: TestClient, headers: dict[str, str], name: str = "Rent"
) -> int:
    return client.post(
        "/categories", headers=headers, json={"name": name, "classification": "expense"}
    ).json()["id"]


def make_plan(
    client: TestClient, headers: dict[str, str], category_id: int, **overrides
) -> dict:
    body = {
        "name": "Rent",
        "category_id": category_id,
        "amount_cents": 850000,
        "frequency": "monthly",
        "start_date": "2026-11-01",
        **overrides,
    }
    response = client.post("/payment-plans", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def upcoming(client: TestClient, headers: dict[str, str], **params) -> list[dict]:
    response = client.get("/payment-plans/upcoming", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def dates(items: list[dict]) -> list[str]:
    return [item["due_date"] for item in items]


def pay(client: TestClient, headers: dict[str, str], plan_id: int, due: str, **extra):
    return client.post(
        f"/payment-plans/{plan_id}/payments",
        headers=headers,
        json={"due_date": due, **extra},
    )


def skip(client: TestClient, headers: dict[str, str], plan_id: int, due: str):
    return client.post(
        f"/payment-plans/{plan_id}/skips", headers=headers, json={"due_date": due}
    )


def transactions(client: TestClient, headers: dict[str, str]) -> list[dict]:
    return client.get("/transactions", headers=headers).json()["items"]


# --- upcoming and overdue --------------------------------------------------


def test_a_monthly_bill_shows_overdue_then_upcoming(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_plan(client, headers, create_category(client, headers))

    items = upcoming(client, headers)

    # 1 Nov and 1 Dec have passed; 1 Jan is inside the next 30 days; 1 Feb isn't.
    assert [(item["due_date"], item["status"]) for item in items] == [
        ("2026-11-01", "overdue"),
        ("2026-12-01", "overdue"),
        ("2027-01-01", "upcoming"),
    ]


def test_a_payment_due_today_is_upcoming_not_overdue(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_plan(
        client, headers, create_category(client, headers), start_date="2026-12-15"
    )

    assert [item["status"] for item in upcoming(client, headers, days=0)] == [
        "upcoming"
    ]


def test_a_plan_that_started_in_the_past_counts_earlier_dates_as_overdue(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_plan(
        client,
        headers,
        create_category(client, headers),
        frequency="weekly",
        start_date="2026-11-24",
    )

    items = upcoming(client, headers, days=0)

    assert dates(items) == ["2026-11-24", "2026-12-01", "2026-12-08", "2026-12-15"]
    assert [item["status"] for item in items] == ["overdue"] * 3 + ["upcoming"]


def test_days_controls_how_far_ahead_to_look(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_plan(client, headers, create_category(client, headers))

    assert "2027-02-01" not in dates(upcoming(client, headers, days=30))
    assert "2027-02-01" in dates(upcoming(client, headers, days=60))


@pytest.mark.parametrize("days", [-1, 366, "soon"])
def test_bad_days_value_is_rejected(client: TestClient, today: date, days) -> None:
    headers = auth_headers(client, "alice@example.com")

    response = client.get(
        "/payment-plans/upcoming", headers=headers, params={"days": days}
    )

    assert response.status_code == 422


def test_a_future_plan_does_not_show_until_it_is_near(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_plan(
        client, headers, create_category(client, headers), start_date="2027-03-01"
    )

    assert upcoming(client, headers) == []
    assert dates(upcoming(client, headers, days=100)) == ["2027-03-01"]


def test_nothing_shows_after_the_end_date(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_plan(client, headers, create_category(client, headers), end_date="2026-12-01")

    assert dates(upcoming(client, headers, days=365)) == ["2026-11-01", "2026-12-01"]


def test_the_list_is_sorted_by_date_then_name(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    make_plan(client, headers, category_id, name="Zip", start_date="2026-12-20")
    make_plan(client, headers, category_id, name="Alpha", start_date="2026-12-20")
    make_plan(client, headers, category_id, name="Early", start_date="2026-12-16")

    items = upcoming(client, headers)

    assert [(item["due_date"], item["plan_name"]) for item in items] == [
        ("2026-12-16", "Early"),
        ("2026-12-20", "Alpha"),
        ("2026-12-20", "Zip"),
    ]


def test_upcoming_items_carry_what_the_screen_needs(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    plan = make_plan(client, headers, category_id, start_date="2026-12-20")

    assert upcoming(client, headers) == [
        {
            "plan_id": plan["id"],
            "plan_name": "Rent",
            "category_id": category_id,
            "due_date": "2026-12-20",
            "amount_cents": 850000,
            "status": "upcoming",
        }
    ]


def test_upcoming_only_shows_your_own_plans(client: TestClient, today: date) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    make_plan(client, alice, create_category(client, alice))

    assert upcoming(client, bob) == []


# --- paying ----------------------------------------------------------------


def test_paying_creates_the_right_transaction(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    plan = make_plan(client, headers, category_id)

    response = pay(client, headers, plan["id"], "2026-12-01")

    assert response.status_code == 201
    payment = response.json()
    assert payment["status"] == "paid"
    assert payment["due_date"] == "2026-12-01"
    assert payment["amount_cents"] == 850000
    assert payment["paid_on"] == "2026-12-15"  # defaults to today
    (transaction,) = transactions(client, headers)
    assert transaction["id"] == payment["transaction_id"]
    assert transaction["amount_cents"] == -850000  # money out is negative (D15)
    assert transaction["occurred_on"] == "2026-12-15"
    assert transaction["description"] == "Rent"
    assert transaction["category_id"] == category_id


def test_the_actual_amount_and_date_can_differ_from_the_plan(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))

    payment = pay(
        client,
        headers,
        plan["id"],
        "2026-12-01",
        amount_cents=860050,
        paid_on="2026-12-03",
    ).json()

    assert payment["amount_cents"] == 860050
    assert payment["paid_on"] == "2026-12-03"
    (transaction,) = transactions(client, headers)
    assert transaction["amount_cents"] == -860050
    assert transaction["occurred_on"] == "2026-12-03"


def test_a_paid_due_date_leaves_the_upcoming_list(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))

    pay(client, headers, plan["id"], "2026-11-01")

    assert dates(upcoming(client, headers)) == ["2026-12-01", "2027-01-01"]


def test_paying_the_same_due_date_twice_is_refused(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    pay(client, headers, plan["id"], "2026-12-01")

    second = pay(client, headers, plan["id"], "2026-12-01")

    assert second.status_code == 409
    assert len(transactions(client, headers)) == 1  # no second transaction


def test_a_future_due_date_can_be_paid_early(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))

    assert pay(client, headers, plan["id"], "2027-01-01").status_code == 201


@pytest.mark.parametrize("due", ["2026-12-02", "2026-10-01", "2027-01-31"])
def test_a_date_that_is_not_a_due_date_is_refused(
    client: TestClient, today: date, due: str
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))

    response = pay(client, headers, plan["id"], due)

    assert response.status_code == 422
    assert transactions(client, headers) == []


def test_a_due_date_after_the_end_date_is_refused(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(
        client, headers, create_category(client, headers), end_date="2026-12-01"
    )

    assert pay(client, headers, plan["id"], "2027-01-01").status_code == 422


@pytest.mark.parametrize(
    "extra",
    [
        {"amount_cents": 0},
        {"amount_cents": -5},
        {"amount_cents": 1.5},
        {"paid_on": "tomorrow"},
    ],
)
def test_bad_payment_details_are_rejected(
    client: TestClient, today: date, extra: dict
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))

    assert pay(client, headers, plan["id"], "2026-12-01", **extra).status_code == 422
    assert transactions(client, headers) == []


def test_paying_needs_a_due_date(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))

    response = client.post(
        f"/payment-plans/{plan['id']}/payments", headers=headers, json={}
    )

    assert response.status_code == 422


def test_paying_into_an_archived_category_is_refused_cleanly(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    plan = make_plan(client, headers, category_id)
    client.post(f"/categories/{category_id}/archive", headers=headers)

    response = pay(client, headers, plan["id"], "2026-12-01")

    assert response.status_code == 409
    assert "archived" in response.json()["detail"]
    assert transactions(client, headers) == []
    assert (
        client.get(f"/payment-plans/{plan['id']}/payments", headers=headers).json()
        == []
    )


def test_restoring_the_category_lets_the_payment_through(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    plan = make_plan(client, headers, category_id)
    client.post(f"/categories/{category_id}/archive", headers=headers)
    client.post(f"/categories/{category_id}/restore", headers=headers)

    assert pay(client, headers, plan["id"], "2026-12-01").status_code == 201


# --- stats -----------------------------------------------------------------


def test_stats_follow_the_payments(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    pay(
        client,
        headers,
        plan["id"],
        "2026-11-01",
        amount_cents=850000,
        paid_on="2026-11-02",
    )
    pay(
        client,
        headers,
        plan["id"],
        "2026-12-01",
        amount_cents=870000,
        paid_on="2026-12-04",
    )

    stats = client.get(f"/payment-plans/{plan['id']}", headers=headers).json()["stats"]

    assert stats["payments_completed"] == 2
    assert stats["total_paid_cents"] == 1720000
    assert stats["next_due_date"] == "2027-01-01"
    assert stats["paid_this_month"] == 1  # only the one paid in December
    assert stats["paid_this_year"] == 2
    assert stats["remaining_payments"] is None


def test_next_due_date_can_be_an_overdue_date(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    pay(client, headers, plan["id"], "2026-12-01")  # but 1 Nov was never dealt with

    stats = client.get(f"/payment-plans/{plan['id']}", headers=headers).json()["stats"]

    assert stats["next_due_date"] == "2026-11-01"


def test_remaining_payments_count_down_and_the_next_date_runs_out(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(
        client, headers, create_category(client, headers), end_date="2026-12-01"
    )
    url = f"/payment-plans/{plan['id']}"
    assert client.get(url, headers=headers).json()["stats"]["remaining_payments"] == 2

    pay(client, headers, plan["id"], "2026-11-01")
    skip(client, headers, plan["id"], "2026-12-01")

    stats = client.get(url, headers=headers).json()["stats"]
    assert stats["remaining_payments"] == 0
    assert stats["next_due_date"] is None
    assert stats["payments_completed"] == 1  # a skip is not a payment


def test_the_list_shows_stats_for_every_plan(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    first = make_plan(client, headers, category_id, name="A plan")
    make_plan(client, headers, category_id, name="B plan")
    pay(client, headers, first["id"], "2026-11-01")

    plans = client.get("/payment-plans", headers=headers).json()

    assert [plan["stats"]["payments_completed"] for plan in plans] == [1, 0]


def test_payments_history_is_newest_due_date_first(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    pay(client, headers, plan["id"], "2026-11-01")
    skip(client, headers, plan["id"], "2026-12-01")

    history = client.get(
        f"/payment-plans/{plan['id']}/payments", headers=headers
    ).json()

    assert [(item["due_date"], item["status"]) for item in history] == [
        ("2026-12-01", "skipped"),
        ("2026-11-01", "paid"),
    ]


def test_deleting_the_transaction_keeps_the_payment_and_its_totals(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    payment = pay(client, headers, plan["id"], "2026-12-01").json()
    client.delete(f"/transactions/{payment['transaction_id']}", headers=headers)

    history = client.get(
        f"/payment-plans/{plan['id']}/payments", headers=headers
    ).json()
    stats = client.get(f"/payment-plans/{plan['id']}", headers=headers).json()["stats"]

    assert history[0]["status"] == "paid"
    assert history[0]["transaction_id"] is None
    assert stats["total_paid_cents"] == 850000


# --- skipping --------------------------------------------------------------


def test_skipping_removes_it_from_the_list_without_a_transaction(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))

    response = skip(client, headers, plan["id"], "2026-11-01")

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "skipped"
    assert body["amount_cents"] is None
    assert body["paid_on"] is None
    assert body["transaction_id"] is None
    assert dates(upcoming(client, headers)) == ["2026-12-01", "2027-01-01"]
    assert transactions(client, headers) == []


def test_a_skipped_date_cannot_be_paid_or_skipped_again(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    skip(client, headers, plan["id"], "2026-11-01")

    assert pay(client, headers, plan["id"], "2026-11-01").status_code == 409
    assert skip(client, headers, plan["id"], "2026-11-01").status_code == 409


def test_a_paid_date_cannot_be_skipped(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    pay(client, headers, plan["id"], "2026-11-01")

    assert skip(client, headers, plan["id"], "2026-11-01").status_code == 409


def test_skipping_a_date_that_is_not_due_is_refused(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))

    assert skip(client, headers, plan["id"], "2026-11-02").status_code == 422


def test_undoing_a_skip_brings_the_date_back(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    skip(client, headers, plan["id"], "2026-11-01")

    response = client.delete(
        f"/payment-plans/{plan['id']}/skips/2026-11-01", headers=headers
    )

    assert response.status_code == 204
    assert "2026-11-01" in dates(upcoming(client, headers))
    assert pay(client, headers, plan["id"], "2026-11-01").status_code == 201


def test_a_paid_payment_cannot_be_undone_as_a_skip(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    pay(client, headers, plan["id"], "2026-11-01")

    response = client.delete(
        f"/payment-plans/{plan['id']}/skips/2026-11-01", headers=headers
    )

    assert response.status_code == 409
    assert len(transactions(client, headers)) == 1


def test_undoing_a_skip_that_does_not_exist_is_404(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))

    response = client.delete(
        f"/payment-plans/{plan['id']}/skips/2026-11-01", headers=headers
    )

    assert response.status_code == 404


def test_a_bad_date_in_the_skip_path_is_rejected(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))

    response = client.delete(
        f"/payment-plans/{plan['id']}/skips/not-a-date", headers=headers
    )

    assert response.status_code == 422


# --- changing a plan after payments exist ----------------------------------


def test_changing_the_amount_leaves_past_payments_alone(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))
    pay(client, headers, plan["id"], "2026-11-01")

    client.patch(
        f"/payment-plans/{plan['id']}", headers=headers, json={"amount_cents": 900000}
    )

    (transaction,) = transactions(client, headers)
    assert transaction["amount_cents"] == -850000
    upcoming_item = next(
        i for i in upcoming(client, headers) if i["due_date"] == "2026-12-01"
    )
    assert (
        upcoming_item["amount_cents"] == 900000
    )  # future dates use the new amount (D19)
