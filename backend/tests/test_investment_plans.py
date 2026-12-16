# backend/tests/test_investment_plans.py
"""Investment contributions: a plan like a bill, but for the Investments section.
Paying one records money out (a negative transaction) in that category."""

from datetime import date

from fastapi.testclient import TestClient

PASSWORD = "longenough"


def auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    response = client.post(
        "/auth/login", data={"username": email, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def make_category(
    client: TestClient,
    headers: dict[str, str],
    name: str = "Zeta fund",
    classification: str = "investment",
) -> int:
    return client.post(
        "/categories",
        headers=headers,
        json={"name": name, "classification": classification},
    ).json()["id"]


def investment_body(category_id: int, **overrides) -> dict:
    return {
        "plan_type": "investment",
        "name": "Tax-free savings",
        "category_id": category_id,
        "amount_cents": 250_000,
        "frequency": "monthly",
        "start_date": "2027-01-01",
        **overrides,
    }


def make_investment(client: TestClient, headers: dict[str, str], **overrides) -> dict:
    category = overrides.pop("category_id", None) or make_category(client, headers)
    response = client.post(
        "/payment-plans", headers=headers, json=investment_body(category, **overrides)
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_an_investment_plan_can_be_created(client: TestClient) -> None:
    headers = auth_headers(client, "inv1@example.com")

    plan = make_investment(client, headers)

    assert plan["plan_type"] == "investment"
    assert plan["amount_cents"] == 250_000
    assert plan["debt"] is None


def test_plan_type_defaults_to_bill(client: TestClient) -> None:
    headers = auth_headers(client, "inv2@example.com")
    category = make_category(client, headers, "Zeta spending", "expense")
    body = investment_body(category)
    del body["plan_type"]

    response = client.post("/payment-plans", headers=headers, json=body)

    assert response.status_code == 201
    assert response.json()["plan_type"] == "bill"


def test_an_investment_needs_an_investments_category(client: TestClient) -> None:
    headers = auth_headers(client, "inv3@example.com")
    expense = make_category(client, headers, "Zeta spending", "expense")

    response = client.post(
        "/payment-plans", headers=headers, json=investment_body(expense)
    )

    assert response.status_code == 422
    assert "Investments" in response.json()["detail"]


def test_a_bill_cannot_use_an_investments_category(client: TestClient) -> None:
    headers = auth_headers(client, "inv4@example.com")
    fund = make_category(client, headers)

    response = client.post(
        "/payment-plans",
        headers=headers,
        json=investment_body(fund, plan_type="bill"),
    )

    assert response.status_code == 422


def test_a_loan_cannot_be_made_through_the_plain_endpoint(client: TestClient) -> None:
    headers = auth_headers(client, "inv5@example.com")
    fund = make_category(client, headers)

    response = client.post(
        "/payment-plans", headers=headers, json=investment_body(fund, plan_type="debt")
    )

    assert response.status_code == 422


def test_paying_a_contribution_records_money_out(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "inv6@example.com")
    plan = make_investment(client, headers, start_date="2026-12-01")

    response = client.post(
        f"/payment-plans/{plan['id']}/payments",
        headers=headers,
        json={"due_date": "2026-12-01"},
    )

    assert response.status_code == 201
    listing = client.get("/transactions", headers=headers).json()
    items = listing["items"] if isinstance(listing, dict) else listing
    assert [t["amount_cents"] for t in items] == [-250_000]
    assert items[0]["category_id"] == plan["category_id"]


def test_an_investment_shows_up_in_upcoming_and_the_calendar(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "inv7@example.com")
    plan = make_investment(client, headers, start_date="2026-12-20")

    upcoming = client.get("/payment-plans/upcoming", headers=headers).json()
    calendar = client.get(
        "/payment-plans/calendar",
        headers=headers,
        params={"from": "2026-12-01", "to": "2026-12-31"},
    ).json()

    assert [item["plan_id"] for item in upcoming] == [plan["id"]]
    assert [item["plan_id"] for item in calendar] == [plan["id"]]


def test_the_category_of_an_investment_must_stay_in_investments(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "inv8@example.com")
    plan = make_investment(client, headers)
    expense = make_category(client, headers, "Zeta spending", "expense")

    response = client.patch(
        f"/payment-plans/{plan['id']}", headers=headers, json={"category_id": expense}
    )

    assert response.status_code == 422


def test_an_investments_category_in_use_cannot_be_deleted(client: TestClient) -> None:
    headers = auth_headers(client, "inv9@example.com")
    plan = make_investment(client, headers)

    response = client.delete(f"/categories/{plan['category_id']}", headers=headers)

    assert response.status_code == 409


def test_another_users_investment_is_not_found(client: TestClient) -> None:
    owner = auth_headers(client, "inv10@example.com")
    other = auth_headers(client, "inv11@example.com")
    plan = make_investment(client, owner)

    assert client.get(f"/payment-plans/{plan['id']}", headers=other).status_code == 404
