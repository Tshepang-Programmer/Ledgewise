# backend/tests/test_debt_plans.py
"""Debt plans: creating them, the schedule, rate changes, and how they behave
in the planner. "Today" is 15 Dec 2026 (see conftest); the loan below starts on
1 Jan 2027, so nothing has been due yet unless a test says otherwise."""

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
    name: str = "Zeta loan",
    classification: str = "debt",
) -> int:
    return client.post(
        "/categories",
        headers=headers,
        json={"name": name, "classification": classification},
    ).json()["id"]


def debt_body(category_id: int, **overrides) -> dict:
    return {
        "name": "Car loan",
        "category_id": category_id,
        "principal_cents": 10_000_000,  # R100 000
        "rate_bp": 1200,  # 12%
        "term_months": 12,
        "first_payment_date": "2027-01-01",
        **overrides,
    }


def make_debt(
    client: TestClient, headers: dict[str, str], category_id: int, **overrides
) -> dict:
    response = client.post(
        "/payment-plans/debts",
        headers=headers,
        json=debt_body(category_id, **overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()


def amortisation(client: TestClient, headers: dict[str, str], plan_id: int) -> dict:
    response = client.get(f"/payment-plans/{plan_id}/amortisation", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def pay(client: TestClient, headers: dict[str, str], plan_id: int, due: str, **extra):
    return client.post(
        f"/payment-plans/{plan_id}/payments",
        headers=headers,
        json={"due_date": due, **extra},
    )


def upcoming(
    client: TestClient, headers: dict[str, str], days: int = 365
) -> list[dict]:
    return client.get(
        "/payment-plans/upcoming", headers=headers, params={"days": days}
    ).json()


def rate_change(
    client: TestClient, headers: dict[str, str], plan_id: int, on: str, bp: int
):
    return client.post(
        f"/payment-plans/{plan_id}/rate-changes",
        headers=headers,
        json={"effective_date": on, "rate_bp": bp},
    )


# --- auth ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/payment-plans/debts"),
        ("patch", "/payment-plans/1/debt"),
        ("get", "/payment-plans/1/amortisation"),
        ("get", "/payment-plans/1/rate-changes"),
        ("post", "/payment-plans/1/rate-changes"),
        ("delete", "/payment-plans/1/rate-changes/1"),
    ],
)
def test_debt_endpoints_need_login(client: TestClient, method: str, path: str) -> None:
    assert getattr(client, method)(path).status_code == 401


# --- creating --------------------------------------------------------------


def test_creating_a_debt_plan(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)

    plan = make_debt(client, headers, category_id)

    assert plan["plan_type"] == "debt"
    assert plan["frequency"] == "monthly"
    assert plan["start_date"] == "2027-01-01"
    assert plan["category_id"] == category_id
    assert plan["amount_cents"] == 888_488  # R8 884.88, the D20 test vector
    assert plan["debt"]["balance_cents"] == 10_000_000
    assert plan["debt"]["rate_bp"] == 1200
    assert plan["debt"]["starting_rate_bp"] == 1200
    assert plan["debt"]["term_months"] == 12
    assert plan["debt"]["instalment_mode"] == "keep_end_date"
    assert plan["debt"]["instalment_cents"] == 888_488
    assert plan["debt"]["payments_remaining"] == 12
    assert plan["debt"]["payoff_date"] == "2027-12-01"
    assert plan["debt"]["never_paid_off"] is False


def test_the_home_loan_vector_through_the_api(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(
        client,
        headers,
        create_category(client, headers),
        principal_cents=100_000_000,
        rate_bp=1175,
        term_months=240,
    )

    assert plan["debt"]["instalment_cents"] == 1_083_707  # R10 837.07
    assert plan["stats"]["remaining_payments"] == 240


def test_a_debt_plan_needs_a_debt_category(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    expense = create_category(client, headers, "Zeta spending", "expense")

    response = client.post(
        "/payment-plans/debts", headers=headers, json=debt_body(expense)
    )

    assert response.status_code == 422


def test_an_unknown_category_is_404(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")

    response = client.post(
        "/payment-plans/debts", headers=headers, json=debt_body(999_999)
    )

    assert response.status_code == 404


def test_another_users_category_is_404(client: TestClient, today: date) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    category_id = create_category(client, alice)

    response = client.post(
        "/payment-plans/debts", headers=bob, json=debt_body(category_id)
    )

    assert response.status_code == 404


def test_an_archived_category_is_refused(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    client.post(f"/categories/{category_id}/archive", headers=headers)

    response = client.post(
        "/payment-plans/debts", headers=headers, json=debt_body(category_id)
    )

    assert response.status_code == 409


def test_a_bill_cannot_use_a_debt_category(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)

    response = client.post(
        "/payment-plans",
        headers=headers,
        json={
            "name": "Rent",
            "category_id": category_id,
            "amount_cents": 1000,
            "frequency": "monthly",
            "start_date": "2027-01-01",
        },
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "overrides",
    [
        {"principal_cents": 0},
        {"principal_cents": -5},
        {"rate_bp": -1},
        {"rate_bp": 10_001},
        {"rate_bp": 11.75},
        {"term_months": 0},
        {"term_months": 601},
        {"name": "   "},
        {"first_payment_date": "soon"},
        {"instalment_mode": "whenever"},
    ],
)
def test_bad_loan_terms_are_rejected(
    client: TestClient, today: date, overrides: dict
) -> None:
    headers = auth_headers(client, "alice@example.com")
    body = debt_body(create_category(client, headers), **overrides)

    assert (
        client.post("/payment-plans/debts", headers=headers, json=body).status_code
        == 422
    )


def test_a_zero_rate_loan_is_allowed(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")

    plan = make_debt(client, headers, create_category(client, headers), rate_bp=0)

    assert plan["amount_cents"] == 833_333  # 10 000 000 / 12, rounded
    assert plan["debt"]["interest_to_come_cents"] == 0


def test_bills_have_no_debt_summary(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    expense = create_category(client, headers, "Zeta spending", "expense")
    bill = client.post(
        "/payment-plans",
        headers=headers,
        json={
            "name": "Rent",
            "category_id": expense,
            "amount_cents": 1000,
            "frequency": "monthly",
            "start_date": "2027-01-01",
        },
    ).json()

    assert bill["debt"] is None


def test_the_list_and_single_read_include_the_debt_summary(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    listed = client.get("/payment-plans", headers=headers).json()
    single = client.get(f"/payment-plans/{plan['id']}", headers=headers).json()

    assert listed[0]["debt"]["balance_cents"] == 10_000_000
    assert single["debt"] == listed[0]["debt"]


# --- the schedule ----------------------------------------------------------


def test_the_amortisation_has_a_row_per_month_ending_at_zero(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    result = amortisation(client, headers, plan["id"])

    rows = result["rows"]
    assert len(rows) == 12
    assert rows[0]["due_date"] == "2027-01-01"
    assert rows[0]["interest_cents"] == 100_000
    assert rows[0]["scheduled_cents"] == 888_488
    assert rows[-1]["closing_cents"] == 0
    assert all(row["status"] == "scheduled" for row in rows)
    assert result["summary"] == plan["debt"]


def test_amortisation_of_a_bill_is_refused(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    expense = create_category(client, headers, "Zeta spending", "expense")
    bill = client.post(
        "/payment-plans",
        headers=headers,
        json={
            "name": "Rent",
            "category_id": expense,
            "amount_cents": 1000,
            "frequency": "monthly",
            "start_date": "2027-01-01",
        },
    ).json()

    response = client.get(f"/payment-plans/{bill['id']}/amortisation", headers=headers)

    assert response.status_code == 409


def test_amortisation_of_someone_elses_plan_is_404(
    client: TestClient, today: date
) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    plan = make_debt(client, alice, create_category(client, alice))

    response = client.get(f"/payment-plans/{plan['id']}/amortisation", headers=bob)

    assert response.status_code == 404


def test_an_overdue_instalment_adds_interest_to_the_balance(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(
        client,
        headers,
        create_category(client, headers),
        first_payment_date="2026-12-01",
    )

    result = amortisation(client, headers, plan["id"])

    assert result["rows"][0]["status"] == "overdue"
    assert result["summary"]["balance_cents"] == 10_100_000
    assert result["summary"]["interest_so_far_cents"] == 100_000


# --- paying ----------------------------------------------------------------


def test_paying_an_instalment_uses_the_calculated_amount(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    plan = make_debt(client, headers, category_id)

    payment = pay(client, headers, plan["id"], "2027-01-01").json()

    assert payment["amount_cents"] == 888_488
    (transaction,) = client.get("/transactions", headers=headers).json()["items"]
    assert transaction["amount_cents"] == -888_488
    assert transaction["category_id"] == category_id
    assert transaction["description"] == "Car loan"


def test_paying_lowers_the_balance_by_the_principal_part(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    pay(client, headers, plan["id"], "2027-01-01")
    result = amortisation(client, headers, plan["id"])

    assert result["rows"][0]["status"] == "paid"
    # 888 488 paid, 100 000 of it interest: 788 488 off the loan.
    assert result["summary"]["balance_cents"] == 10_000_000 - 788_488
    assert result["summary"]["principal_repaid_cents"] == 788_488
    assert result["summary"]["payments_remaining"] == 11


def test_paying_more_than_the_instalment_shortens_the_loan(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    pay(client, headers, plan["id"], "2027-01-01", amount_cents=3_000_000)
    result = amortisation(client, headers, plan["id"])

    assert len(result["rows"]) < 12
    assert result["summary"]["payoff_date"] < "2027-12-01"


def test_paying_everything_ends_the_plans_due_dates(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    pay(client, headers, plan["id"], "2027-01-01", amount_cents=99_999_999)

    assert upcoming(client, headers) == []
    read = client.get(f"/payment-plans/{plan['id']}", headers=headers).json()
    assert read["debt"]["balance_cents"] == 0
    assert read["debt"]["instalment_cents"] == 0
    assert read["stats"]["next_due_date"] is None
    assert read["stats"]["remaining_payments"] == 0


def test_a_date_after_payoff_cannot_be_paid(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    pay(client, headers, plan["id"], "2027-01-01", amount_cents=99_999_999)

    assert pay(client, headers, plan["id"], "2027-02-01").status_code == 422


def test_a_skipped_month_makes_the_loan_longer(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    response = client.post(
        f"/payment-plans/{plan['id']}/skips",
        headers=headers,
        json={"due_date": "2027-01-01"},
    )

    assert response.status_code == 201
    result = amortisation(client, headers, plan["id"])
    assert result["rows"][0]["status"] == "skipped"
    assert len(result["rows"]) == 14
    assert result["summary"]["balance_cents"] == 10_100_000


def test_undoing_a_skip_restores_the_schedule(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    client.post(
        f"/payment-plans/{plan['id']}/skips",
        headers=headers,
        json={"due_date": "2027-01-01"},
    )

    client.delete(f"/payment-plans/{plan['id']}/skips/2027-01-01", headers=headers)

    assert len(amortisation(client, headers, plan["id"])["rows"]) == 12


# --- upcoming and calendar -------------------------------------------------


def test_upcoming_shows_the_calculated_instalments(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    items = [i for i in upcoming(client, headers) if i["plan_id"] == plan["id"]]

    assert len(items) == 12
    assert items[0]["amount_cents"] == 888_488
    assert items[0]["due_date"] == "2027-01-01"
    assert items[-1]["due_date"] == "2027-12-01"  # the loan's last due date


def test_the_calendar_shows_the_calculated_instalments(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    make_debt(client, headers, create_category(client, headers))

    items = client.get(
        "/payment-plans/calendar",
        headers=headers,
        params={"from": "2027-01-01", "to": "2027-03-31"},
    ).json()

    assert [(i["due_date"], i["amount_cents"]) for i in items] == [
        ("2027-01-01", 888_488),
        ("2027-02-01", 888_488),
        ("2027-03-01", 888_488),
    ]


def test_a_paid_calendar_item_shows_what_was_paid(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    pay(client, headers, plan["id"], "2027-01-01", amount_cents=900_000)

    (item,) = client.get(
        "/payment-plans/calendar",
        headers=headers,
        params={"from": "2027-01-01", "to": "2027-01-31"},
    ).json()

    assert (item["status"], item["amount_cents"]) == ("paid", 900_000)


# --- rate changes ----------------------------------------------------------


def test_recording_a_rate_change(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    response = rate_change(client, headers, plan["id"], "2027-07-01", 1800)

    assert response.status_code == 201
    body = response.json()
    assert body["effective_date"] == "2027-07-01"
    assert body["rate_bp"] == 1800
    assert body["plan_id"] == plan["id"]


def test_a_rate_change_reshapes_the_schedule(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    before = amortisation(client, headers, plan["id"])["rows"]

    rate_change(client, headers, plan["id"], "2027-07-01", 1800)
    after = amortisation(client, headers, plan["id"])["rows"]

    assert [r["rate_bp"] for r in after[:6]] == [1200] * 6
    assert [r["rate_bp"] for r in after[6:]] == [1800] * 6
    assert after[5]["scheduled_cents"] == before[5]["scheduled_cents"]
    assert after[6]["scheduled_cents"] > before[6]["scheduled_cents"]  # keep_end_date
    assert len(after) == 12  # still ends on time
    assert after[-1]["closing_cents"] == 0


def test_a_rate_change_feeds_through_to_upcoming_amounts(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    rate_change(client, headers, plan["id"], "2027-07-01", 1800)

    items = {i["due_date"]: i["amount_cents"] for i in upcoming(client, headers)}

    assert items["2027-06-01"] == 888_488
    assert items["2027-07-01"] > 888_488


def test_the_keep_instalment_mode_changes_the_term_instead(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(
        client,
        headers,
        create_category(client, headers),
        instalment_mode="keep_instalment",
    )

    rate_change(client, headers, plan["id"], "2027-04-01", 3600)
    rows = amortisation(client, headers, plan["id"])["rows"]

    assert {r["scheduled_cents"] for r in rows[:-1]} == {888_488}
    assert len(rows) > 12


def test_the_summary_shows_the_rate_in_force_today(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(
        client,
        headers,
        create_category(client, headers),
        first_payment_date="2026-06-01",
    )
    rate_change(client, headers, plan["id"], "2026-09-01", 1500)  # already in force
    rate_change(client, headers, plan["id"], "2027-03-01", 2000)  # not yet

    read = client.get(f"/payment-plans/{plan['id']}", headers=headers).json()

    assert read["debt"]["rate_bp"] == 1500
    assert read["debt"]["starting_rate_bp"] == 1200  # what the loan began with


def test_rate_changes_are_listed_oldest_first(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    rate_change(client, headers, plan["id"], "2027-09-01", 1500)
    rate_change(client, headers, plan["id"], "2027-04-01", 1400)

    listed = client.get(
        f"/payment-plans/{plan['id']}/rate-changes", headers=headers
    ).json()

    assert [c["effective_date"] for c in listed] == ["2027-04-01", "2027-09-01"]


def test_a_rate_change_must_be_after_the_first_payment(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    assert (
        rate_change(client, headers, plan["id"], "2027-01-01", 1500).status_code == 422
    )
    assert (
        rate_change(client, headers, plan["id"], "2026-06-01", 1500).status_code == 422
    )


def test_two_rate_changes_on_one_date_are_refused(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    rate_change(client, headers, plan["id"], "2027-07-01", 1500)

    assert (
        rate_change(client, headers, plan["id"], "2027-07-01", 1600).status_code == 409
    )


@pytest.mark.parametrize("rate_bp", [-1, 10_001, 12.5])
def test_a_bad_new_rate_is_rejected(client: TestClient, today: date, rate_bp) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    assert (
        rate_change(client, headers, plan["id"], "2027-07-01", rate_bp).status_code
        == 422
    )


def test_a_bill_has_no_rate(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    expense = create_category(client, headers, "Zeta spending", "expense")
    bill = client.post(
        "/payment-plans",
        headers=headers,
        json={
            "name": "Rent",
            "category_id": expense,
            "amount_cents": 1000,
            "frequency": "monthly",
            "start_date": "2027-01-01",
        },
    ).json()

    assert (
        rate_change(client, headers, bill["id"], "2027-07-01", 1500).status_code == 409
    )


def test_deleting_a_rate_change_restores_the_schedule(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    before = amortisation(client, headers, plan["id"])["rows"]
    change = rate_change(client, headers, plan["id"], "2027-07-01", 1800).json()

    response = client.delete(
        f"/payment-plans/{plan['id']}/rate-changes/{change['id']}", headers=headers
    )

    assert response.status_code == 204
    assert amortisation(client, headers, plan["id"])["rows"] == before


def test_deleting_a_missing_rate_change_is_404(client: TestClient, today: date) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    response = client.delete(
        f"/payment-plans/{plan['id']}/rate-changes/999999", headers=headers
    )

    assert response.status_code == 404


def test_rate_changes_are_private_to_their_owner(
    client: TestClient, today: date
) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    plan = make_debt(client, alice, create_category(client, alice))
    change = rate_change(client, alice, plan["id"], "2027-07-01", 1800).json()
    url = f"/payment-plans/{plan['id']}/rate-changes"

    assert client.get(url, headers=bob).status_code == 404
    assert rate_change(client, bob, plan["id"], "2027-08-01", 1500).status_code == 404
    assert client.delete(f"{url}/{change['id']}", headers=bob).status_code == 404
    assert len(client.get(url, headers=alice).json()) == 1


def test_a_rate_change_id_from_another_plan_is_404(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    first = make_debt(client, headers, category_id)
    second = make_debt(client, headers, category_id, name="Second loan")
    change = rate_change(client, headers, first["id"], "2027-07-01", 1800).json()

    response = client.delete(
        f"/payment-plans/{second['id']}/rate-changes/{change['id']}", headers=headers
    )

    assert response.status_code == 404


# --- changing a debt plan --------------------------------------------------


def test_the_repayment_mode_can_change_at_any_time(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    pay(client, headers, plan["id"], "2027-01-01")

    response = client.patch(
        f"/payment-plans/{plan['id']}/debt",
        headers=headers,
        json={"instalment_mode": "keep_instalment"},
    )

    assert response.status_code == 200
    assert response.json()["debt"]["instalment_mode"] == "keep_instalment"


def test_loan_terms_can_change_before_any_payment(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    response = client.patch(
        f"/payment-plans/{plan['id']}/debt",
        headers=headers,
        json={
            "principal_cents": 5_000_000,
            "term_months": 6,
            "first_payment_date": "2027-02-01",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["start_date"] == "2027-02-01"
    assert body["debt"]["principal_cents"] == 5_000_000
    assert body["debt"]["term_months"] == 6
    assert body["debt"]["payments_remaining"] == 6
    assert body["amount_cents"] == body["debt"]["instalment_cents"]


def test_loan_terms_are_locked_once_a_payment_exists(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    pay(client, headers, plan["id"], "2027-01-01")

    response = client.patch(
        f"/payment-plans/{plan['id']}/debt", headers=headers, json={"rate_bp": 900}
    )

    assert response.status_code == 409


def test_loan_terms_are_locked_once_a_skip_exists_too(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    client.post(
        f"/payment-plans/{plan['id']}/skips",
        headers=headers,
        json={"due_date": "2027-01-01"},
    )

    response = client.patch(
        f"/payment-plans/{plan['id']}/debt", headers=headers, json={"term_months": 24}
    )

    assert response.status_code == 409


def test_the_first_payment_cannot_move_past_a_rate_change(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    rate_change(client, headers, plan["id"], "2027-03-01", 1500)

    response = client.patch(
        f"/payment-plans/{plan['id']}/debt",
        headers=headers,
        json={"first_payment_date": "2027-04-01"},
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "body",
    [{}, {"rate_bp": None}, {"term_months": 0}, {"instalment_mode": "sometimes"}],
)
def test_bad_loan_updates_are_rejected(
    client: TestClient, today: date, body: dict
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    response = client.patch(
        f"/payment-plans/{plan['id']}/debt", headers=headers, json=body
    )

    assert response.status_code == 422


def test_the_loan_settings_of_a_bill_are_refused(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    expense = create_category(client, headers, "Zeta spending", "expense")
    bill = client.post(
        "/payment-plans",
        headers=headers,
        json={
            "name": "Rent",
            "category_id": expense,
            "amount_cents": 1000,
            "frequency": "monthly",
            "start_date": "2027-01-01",
        },
    ).json()

    response = client.patch(
        f"/payment-plans/{bill['id']}/debt", headers=headers, json={"rate_bp": 900}
    )

    assert response.status_code == 409


def test_loan_settings_of_someone_elses_plan_are_404(
    client: TestClient, today: date
) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    plan = make_debt(client, alice, create_category(client, alice))

    response = client.patch(
        f"/payment-plans/{plan['id']}/debt", headers=bob, json={"rate_bp": 900}
    )

    assert response.status_code == 404


def test_a_debt_plan_can_be_renamed_and_recategorised(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    other = create_category(client, headers, "Zeta card")

    response = client.patch(
        f"/payment-plans/{plan['id']}",
        headers=headers,
        json={"name": "Renamed", "category_id": other},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Renamed"
    assert response.json()["category_id"] == other


def test_a_debt_plan_cannot_move_to_an_expense_category(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    expense = create_category(client, headers, "Zeta spending", "expense")

    response = client.patch(
        f"/payment-plans/{plan['id']}", headers=headers, json={"category_id": expense}
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {"amount_cents": 5},
        {"frequency": "weekly"},
        {"start_date": "2027-05-01"},
        {"end_date": None},
    ],
)
def test_the_generic_update_cannot_touch_loan_terms(
    client: TestClient, today: date, body: dict
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    response = client.patch(f"/payment-plans/{plan['id']}", headers=headers, json=body)

    assert response.status_code == 422


# --- deleting --------------------------------------------------------------


def test_deleting_a_debt_plan_removes_its_schedule_but_keeps_its_transactions(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))
    pay(client, headers, plan["id"], "2027-01-01")
    rate_change(client, headers, plan["id"], "2027-07-01", 1800)

    response = client.delete(f"/payment-plans/{plan['id']}", headers=headers)

    assert response.status_code == 204
    assert (
        client.get(
            f"/payment-plans/{plan['id']}/amortisation", headers=headers
        ).status_code
        == 404
    )
    assert len(client.get("/transactions", headers=headers).json()["items"]) == 1


def test_a_category_used_by_a_debt_plan_cannot_be_deleted(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    make_debt(client, headers, category_id)
    client.post(f"/categories/{category_id}/archive", headers=headers)

    assert (
        client.delete(f"/categories/{category_id}", headers=headers).status_code == 409
    )


# --- one user's loans don't leak into another's ----------------------------


def test_another_users_debt_plans_are_invisible(
    client: TestClient, today: date
) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    make_debt(client, alice, create_category(client, alice))

    assert client.get("/payment-plans", headers=bob).json() == []
    assert upcoming(client, bob) == []


# --- the preview -----------------------------------------------------------


def preview(client: TestClient, headers: dict[str, str], **params):
    return client.get(
        "/payment-plans/debt-preview",
        headers=headers,
        params={
            "principal_cents": 10_000_000,
            "rate_bp": 1200,
            "term_months": 12,
            **params,
        },
    )


def test_preview_needs_login(client: TestClient) -> None:
    assert client.get("/payment-plans/debt-preview").status_code == 401


def test_preview_matches_the_test_vectors(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    short = preview(client, headers).json()
    home = preview(
        client, headers, principal_cents=100_000_000, rate_bp=1175, term_months=240
    ).json()

    assert short["instalment_cents"] == 888_488
    assert home["instalment_cents"] == 1_083_707


def test_preview_totals_add_up(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    body = preview(client, headers).json()

    assert body["total_paid_cents"] == 10_000_000 + body["total_interest_cents"]
    assert 0 < body["total_interest_cents"] < 10_000_000


def test_preview_of_a_loan_with_no_interest(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    body = preview(client, headers, rate_bp=0).json()

    assert body["total_interest_cents"] == 0
    assert body["total_paid_cents"] == 10_000_000


def test_preview_agrees_with_the_plan_it_would_create(
    client: TestClient, today: date
) -> None:
    headers = auth_headers(client, "alice@example.com")
    plan = make_debt(client, headers, create_category(client, headers))

    body = preview(client, headers).json()

    assert body["instalment_cents"] == plan["amount_cents"]
    assert body["total_interest_cents"] == plan["debt"]["interest_to_come_cents"]


@pytest.mark.parametrize(
    "params",
    [
        {"principal_cents": 0},
        {"rate_bp": -1},
        {"rate_bp": 10_001},
        {"term_months": 0},
        {"term_months": 601},
        {"principal_cents": "lots"},
    ],
)
def test_preview_rejects_bad_numbers(client: TestClient, params: dict) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert preview(client, headers, **params).status_code == 422
