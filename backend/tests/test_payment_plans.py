# backend/tests/test_payment_plans.py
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
    client: TestClient,
    headers: dict[str, str],
    name: str = "Rent",
    classification: str = "expense",
) -> int:
    response = client.post(
        "/categories",
        headers=headers,
        json={"name": name, "classification": classification},
    )
    return response.json()["id"]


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


def post_plan(
    client: TestClient, headers: dict[str, str], category_id: int, **overrides
):
    body = {
        "name": "Rent",
        "category_id": category_id,
        "amount_cents": 850000,
        "frequency": "monthly",
        "start_date": "2026-11-01",
        **overrides,
    }
    return client.post("/payment-plans", headers=headers, json=body)


def test_every_endpoint_requires_login(client: TestClient) -> None:
    calls = [
        client.get("/payment-plans"),
        client.post("/payment-plans", json={}),
        client.get("/payment-plans/upcoming"),
        client.get("/payment-plans/1"),
        client.patch("/payment-plans/1", json={"name": "x"}),
        client.delete("/payment-plans/1"),
        client.get("/payment-plans/1/payments"),
        client.post("/payment-plans/1/payments", json={"due_date": "2026-12-01"}),
        client.post("/payment-plans/1/skips", json={"due_date": "2026-12-01"}),
        client.delete("/payment-plans/1/skips/2026-12-01"),
    ]

    assert [call.status_code for call in calls] == [401] * len(calls)


# --- create ----------------------------------------------------------------


def test_create_a_monthly_bill(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)

    response = post_plan(client, headers, category_id)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Rent"
    assert body["plan_type"] == "bill"
    assert body["category_id"] == category_id
    assert body["amount_cents"] == 850000
    assert body["frequency"] == "monthly"
    assert body["start_date"] == "2026-11-01"
    assert body["end_date"] is None
    assert "user_id" not in body


def test_a_new_plan_starts_with_empty_stats(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_plan(client, headers, create_category(client, headers))

    assert plan["stats"] == {
        "payments_completed": 0,
        "total_paid_cents": 0,
        "next_due_date": "2026-11-01",
        "remaining_payments": None,
        "paid_this_month": 0,
        "paid_this_year": 0,
    }


def test_remaining_payments_only_exist_for_plans_with_an_end_date(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)

    plan = make_plan(client, headers, category_id, end_date="2027-02-01")

    # 1 Nov, 1 Dec, 1 Jan, 1 Feb
    assert plan["stats"]["remaining_payments"] == 4


def test_name_is_trimmed(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)

    assert (
        make_plan(client, headers, category_id, name="  Netflix  ")["name"] == "Netflix"
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "x" * 101},
        {"amount_cents": 0},
        {"amount_cents": -100},
        {"amount_cents": 12.5},
        {"amount_cents": 100_000_000_001},
        {"frequency": "daily"},
        {"frequency": "Monthly"},
        {"start_date": "2026-13-01"},
        {"start_date": "soon"},
        {"end_date": "2026-10-31"},  # before the start date
    ],
)
def test_invalid_plans_are_rejected(
    client: TestClient, today: date, overrides: dict
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)

    assert post_plan(client, headers, category_id, **overrides).status_code == 422
    assert client.get("/payment-plans", headers=headers).json() == []


def test_missing_fields_are_rejected(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    full = {
        "name": "Rent",
        "category_id": category_id,
        "amount_cents": 100,
        "frequency": "monthly",
        "start_date": "2026-11-01",
    }

    for missing in full:
        body = {key: value for key, value in full.items() if key != missing}
        assert (
            client.post("/payment-plans", headers=headers, json=body).status_code == 422
        )


def test_end_date_may_equal_the_start_date(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)

    plan = make_plan(client, headers, category_id, end_date="2026-11-01")

    assert plan["stats"]["remaining_payments"] == 1


# --- the category rule -----------------------------------------------------


def test_unknown_category_is_404(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert post_plan(client, headers, 99999).status_code == 404


def test_another_users_category_is_404(client: TestClient, today: date) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    bobs_category = create_category(client, bob)

    assert post_plan(client, alice, bobs_category).status_code == 404


def test_archived_category_is_409(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    client.post(f"/categories/{category_id}/archive", headers=headers)

    assert post_plan(client, headers, category_id).status_code == 409


@pytest.mark.parametrize("classification", ["income", "debt", "investment"])
def test_a_bill_needs_an_expenses_category(
    client: TestClient, today: date, classification: str
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(
        client, headers, name="Other", classification=classification
    )

    response = post_plan(client, headers, category_id)

    assert response.status_code == 422
    assert "Expenses" in response.json()["detail"]


def test_a_subcategory_of_expenses_is_fine(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_category(client, headers, name="Flat costs")
    child = client.post(
        "/categories",
        headers=headers,
        json={"name": "Body corporate", "parent_id": parent},
    ).json()["id"]

    assert post_plan(client, headers, child).status_code == 201


# --- list, read, isolation -------------------------------------------------


def test_list_is_sorted_by_name_and_only_yours(client: TestClient, today: date) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    category_id = create_category(client, alice)
    make_plan(client, alice, category_id, name="rent")
    make_plan(client, alice, category_id, name="Airtime")
    make_plan(client, bob, create_category(client, bob), name="Bob's plan")

    names = [
        plan["name"] for plan in client.get("/payment-plans", headers=alice).json()
    ]

    assert names == ["Airtime", "rent"]


def test_read_one_plan(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = make_plan(client, headers, create_category(client, headers))

    response = client.get(f"/payment-plans/{created['id']}", headers=headers)

    assert response.status_code == 200
    assert response.json() == created


def test_unknown_plan_is_404(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert client.get("/payment-plans/99999", headers=headers).status_code == 404


def test_another_users_plan_is_404_for_every_action(
    client: TestClient, today: date
) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    plan_id = make_plan(client, alice, create_category(client, alice))["id"]
    base = f"/payment-plans/{plan_id}"

    calls = [
        client.get(base, headers=bob),
        client.patch(base, headers=bob, json={"name": "Hacked"}),
        client.delete(base, headers=bob),
        client.get(f"{base}/payments", headers=bob),
        client.post(f"{base}/payments", headers=bob, json={"due_date": "2026-11-01"}),
        client.post(f"{base}/skips", headers=bob, json={"due_date": "2026-11-01"}),
        client.delete(f"{base}/skips/2026-11-01", headers=bob),
    ]

    assert [call.status_code for call in calls] == [404] * len(calls)
    assert client.get(base, headers=alice).json()["name"] == "Rent"
    assert client.get("/transactions", headers=alice).json()["total"] == 0


# --- update ----------------------------------------------------------------


def test_partial_update_leaves_other_fields_alone(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = make_plan(client, headers, create_category(client, headers))

    updated = client.patch(
        f"/payment-plans/{created['id']}",
        headers=headers,
        json={"amount_cents": 900000},
    ).json()

    assert updated["amount_cents"] == 900000
    assert updated["name"] == created["name"]
    assert updated["frequency"] == created["frequency"]
    assert updated["start_date"] == created["start_date"]


def test_update_every_field(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    other = create_category(client, headers, name="Car cover")
    created = make_plan(client, headers, category_id)

    updated = client.patch(
        f"/payment-plans/{created['id']}",
        headers=headers,
        json={
            "name": " Car insurance ",
            "category_id": other,
            "amount_cents": 123456,
            "frequency": "quarterly",
            "start_date": "2026-12-05",
            "end_date": "2028-12-05",
        },
    ).json()

    assert updated["name"] == "Car insurance"
    assert updated["category_id"] == other
    assert updated["amount_cents"] == 123456
    assert updated["frequency"] == "quarterly"
    assert updated["start_date"] == "2026-12-05"
    assert updated["end_date"] == "2028-12-05"


def test_null_end_date_makes_the_plan_ongoing(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = make_plan(
        client, headers, create_category(client, headers), end_date="2027-02-01"
    )

    updated = client.patch(
        f"/payment-plans/{created['id']}", headers=headers, json={"end_date": None}
    ).json()

    assert updated["end_date"] is None
    assert updated["stats"]["remaining_payments"] is None


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"name": None},
        {"name": ""},
        {"category_id": None},
        {"amount_cents": None},
        {"amount_cents": 0},
        {"frequency": None},
        {"frequency": "daily"},
        {"start_date": None},
        {"end_date": "2026-10-01"},  # before the existing start date
        {"start_date": "2027-01-01", "end_date": "2026-12-01"},
    ],
)
def test_invalid_updates_are_rejected_and_change_nothing(
    client: TestClient, today: date, body: dict
) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = make_plan(client, headers, create_category(client, headers))

    response = client.patch(
        f"/payment-plans/{created['id']}", headers=headers, json=body
    )

    assert response.status_code == 422
    assert (
        client.get(f"/payment-plans/{created['id']}", headers=headers).json() == created
    )


def test_moving_a_plan_to_a_bad_category_is_refused(
    client: TestClient, today: date
) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    created = make_plan(client, alice, create_category(client, alice))
    income = create_category(client, alice, name="Pay", classification="income")
    bobs = create_category(client, bob)
    base = f"/payment-plans/{created['id']}"

    assert (
        client.patch(base, headers=alice, json={"category_id": income}).status_code
        == 422
    )
    assert (
        client.patch(base, headers=alice, json={"category_id": bobs}).status_code == 404
    )
    assert (
        client.patch(base, headers=alice, json={"category_id": 99999}).status_code
        == 404
    )


def test_sending_the_same_archived_category_is_not_rechecked(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    created = make_plan(client, headers, category_id)
    client.post(f"/categories/{category_id}/archive", headers=headers)

    response = client.patch(
        f"/payment-plans/{created['id']}",
        headers=headers,
        json={"category_id": category_id, "name": "Rent (flat)"},
    )

    assert response.status_code == 200


# --- delete ----------------------------------------------------------------


def test_delete_a_plan(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = make_plan(client, headers, create_category(client, headers))

    response = client.delete(f"/payment-plans/{created['id']}", headers=headers)

    assert response.status_code == 204
    assert (
        client.get(f"/payment-plans/{created['id']}", headers=headers).status_code
        == 404
    )
    assert client.get("/payment-plans", headers=headers).json() == []


def test_deleting_a_plan_keeps_the_transactions_it_created(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = make_plan(client, headers, create_category(client, headers))
    base = f"/payment-plans/{created['id']}"
    client.post(f"{base}/payments", headers=headers, json={"due_date": "2026-11-01"})

    client.delete(base, headers=headers)

    assert client.get("/transactions", headers=headers).json()["total"] == 1


def test_a_category_used_by_a_plan_cannot_be_deleted(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    plan = make_plan(client, headers, category_id)
    client.post(f"/categories/{category_id}/archive", headers=headers)

    blocked = client.delete(f"/categories/{category_id}", headers=headers)

    assert blocked.status_code == 409
    assert "payment plan" in blocked.json()["detail"]

    client.delete(f"/payment-plans/{plan['id']}", headers=headers)

    assert (
        client.delete(f"/categories/{category_id}", headers=headers).status_code == 204
    )
