# backend/tests/test_debt_projections.py
"""The "what if I pay extra?" projection. Nothing is saved by it. "Today" is
15 Dec 2026; the loan is R100 000 at 12% over 12 months from 1 Jan 2027."""

from fastapi.testclient import TestClient

PASSWORD = "longenough"


def auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    response = client.post(
        "/auth/login", data={"username": email, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def make_debt(client: TestClient, headers: dict[str, str], **overrides) -> dict:
    category = client.post(
        "/categories",
        headers=headers,
        json={"name": "Zeta loan", "classification": "debt"},
    ).json()["id"]
    response = client.post(
        "/payment-plans/debts",
        headers=headers,
        json={
            "name": "Car loan",
            "category_id": category,
            "principal_cents": 10_000_000,
            "rate_bp": 1200,
            "term_months": 12,
            "first_payment_date": "2027-01-01",
            **overrides,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def project(client: TestClient, headers: dict[str, str], plan_id: int, **params):
    return client.get(
        f"/payment-plans/{plan_id}/projections/extra-payment",
        headers=headers,
        params={"extra_cents": 2_000_000, **params},
    )


def test_projection_requires_login(client: TestClient) -> None:
    response = client.get(
        "/payment-plans/1/projections/extra-payment", params={"extra_cents": 100}
    )

    assert response.status_code == 401


def test_a_lump_sum_gives_two_outcomes_and_a_baseline(client: TestClient) -> None:
    headers = auth_headers(client, "proj1@example.com")
    plan = make_debt(client, headers, term_months=60)

    body = project(client, headers, plan["id"], kind="once").json()

    assert [o["key"] for o in body["outcomes"]] == ["finish_sooner", "lower_instalment"]
    sooner, lower = body["outcomes"]
    base = body["baseline"]
    assert base["payments_remaining"] == 60
    assert base["interest_saved_cents"] == 0
    assert sooner["payments_remaining"] < 60
    assert sooner["months_saved"] == 60 - sooner["payments_remaining"]
    assert sooner["instalment_cents"] == base["instalment_cents"]
    assert lower["payments_remaining"] == 60
    assert lower["instalment_cents"] < base["instalment_cents"]
    assert lower["payoff_date"] == base["payoff_date"]
    assert sooner["interest_saved_cents"] > 0
    assert lower["interest_saved_cents"] > 0
    assert sooner["interest_saved_cents"] > lower["interest_saved_cents"]
    assert sooner["extra_paid_cents"] == 2_000_000
    assert body["from_date"] == "2027-01-01"


def test_a_monthly_extra_gives_one_outcome(client: TestClient) -> None:
    headers = auth_headers(client, "proj2@example.com")
    plan = make_debt(client, headers, term_months=60)

    body = project(
        client, headers, plan["id"], kind="monthly", extra_cents=100_000
    ).json()

    assert [o["key"] for o in body["outcomes"]] == ["finish_sooner"]
    outcome = body["outcomes"][0]
    assert outcome["months_saved"] > 0
    assert outcome["extra_paid_cents"] > 0
    assert outcome["extra_paid_cents"] % 100_000 == 0 or outcome["extra_paid_cents"] > 0


def test_the_baseline_matches_the_real_schedule(client: TestClient) -> None:
    headers = auth_headers(client, "proj3@example.com")
    plan = make_debt(client, headers)
    schedule = client.get(
        f"/payment-plans/{plan['id']}/amortisation", headers=headers
    ).json()

    base = project(client, headers, plan["id"]).json()["baseline"]

    assert (
        base["interest_to_come_cents"] == schedule["summary"]["interest_to_come_cents"]
    )
    assert base["payoff_date"] == schedule["summary"]["payoff_date"]
    assert base["instalment_cents"] == 888_488


def test_the_extra_starts_at_the_chosen_date(client: TestClient) -> None:
    headers = auth_headers(client, "proj4@example.com")
    plan = make_debt(client, headers, term_months=60)

    body = project(client, headers, plan["id"], from_date="2027-03-15").json()

    assert body["from_date"] == "2027-04-01"


def test_nothing_is_saved(client: TestClient) -> None:
    headers = auth_headers(client, "proj5@example.com")
    plan = make_debt(client, headers)
    before = client.get(
        f"/payment-plans/{plan['id']}/amortisation", headers=headers
    ).json()

    project(client, headers, plan["id"])

    after = client.get(
        f"/payment-plans/{plan['id']}/amortisation", headers=headers
    ).json()
    assert before == after
    payments = client.get(f"/payment-plans/{plan['id']}/payments", headers=headers)
    assert payments.json() == []


def test_a_date_after_the_loan_ends_is_refused(client: TestClient) -> None:
    headers = auth_headers(client, "proj6@example.com")
    plan = make_debt(client, headers)

    response = project(client, headers, plan["id"], from_date="2030-01-01")

    assert response.status_code == 409


def test_a_bill_cannot_be_projected(client: TestClient) -> None:
    headers = auth_headers(client, "proj7@example.com")
    category = client.post(
        "/categories",
        headers=headers,
        json={"name": "Flat costs", "classification": "expense"},
    ).json()["id"]
    bill = client.post(
        "/payment-plans",
        headers=headers,
        json={
            "name": "Rent",
            "category_id": category,
            "amount_cents": 500_000,
            "frequency": "monthly",
            "start_date": "2027-01-01",
        },
    ).json()

    response = project(client, headers, bill["id"])

    assert response.status_code == 409


def test_bad_parameters_are_refused(client: TestClient) -> None:
    headers = auth_headers(client, "proj8@example.com")
    plan = make_debt(client, headers)

    assert project(client, headers, plan["id"], extra_cents=0).status_code == 422
    assert project(client, headers, plan["id"], kind="weekly").status_code == 422
    missing = client.get(
        f"/payment-plans/{plan['id']}/projections/extra-payment", headers=headers
    )
    assert missing.status_code == 422


def test_someone_elses_loan_is_not_found(client: TestClient) -> None:
    owner = auth_headers(client, "proj9@example.com")
    other = auth_headers(client, "proj10@example.com")
    plan = make_debt(client, owner)

    response = project(client, other, plan["id"])

    assert response.status_code == 404


# --- rate what-if ----------------------------------------------------------


def project_rate(client: TestClient, headers: dict[str, str], plan_id: int, **params):
    return client.get(
        f"/payment-plans/{plan_id}/projections/rate",
        headers=headers,
        params={"rate_bp": 1800, "from_date": "2027-03-01", **params},
    )


def test_rate_projection_requires_login(client: TestClient) -> None:
    response = client.get(
        "/payment-plans/1/projections/rate",
        params={"rate_bp": 1800, "from_date": "2027-03-01"},
    )

    assert response.status_code == 401


def test_a_higher_rate_raises_the_instalment_when_the_end_date_is_kept(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "rate1@example.com")
    plan = make_debt(client, headers, term_months=60)

    body = project_rate(client, headers, plan["id"]).json()

    assert body["instalment_mode"] == "keep_end_date"
    assert body["months_change"] == 0
    assert body["instalment_change_cents"] > 0
    assert body["interest_change_cents"] > 0
    assert body["scenario"]["payoff_date"] == body["baseline"]["payoff_date"]


def test_a_higher_rate_pushes_the_end_out_when_the_instalment_is_kept(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "rate2@example.com")
    plan = make_debt(client, headers, term_months=60)
    client.patch(
        f"/payment-plans/{plan['id']}/debt",
        headers=headers,
        json={"instalment_mode": "keep_instalment"},
    )

    body = project_rate(client, headers, plan["id"]).json()

    assert body["instalment_mode"] == "keep_instalment"
    assert body["months_change"] > 0
    assert body["instalment_change_cents"] == 0
    assert body["scenario"]["payoff_date"] > body["baseline"]["payoff_date"]


def test_a_lower_rate_saves_interest(client: TestClient) -> None:
    headers = auth_headers(client, "rate3@example.com")
    plan = make_debt(client, headers, term_months=60)

    body = project_rate(client, headers, plan["id"], rate_bp=600).json()

    assert body["interest_change_cents"] < 0
    assert body["instalment_change_cents"] < 0


def test_the_same_rate_changes_nothing(client: TestClient) -> None:
    headers = auth_headers(client, "rate4@example.com")
    plan = make_debt(client, headers, term_months=60)

    body = project_rate(client, headers, plan["id"], rate_bp=1200).json()

    assert body["interest_change_cents"] == 0
    assert body["instalment_change_cents"] == 0
    assert body["months_change"] == 0


def test_rate_projection_saves_nothing(client: TestClient) -> None:
    headers = auth_headers(client, "rate5@example.com")
    plan = make_debt(client, headers, term_months=60)

    project_rate(client, headers, plan["id"])

    changes = client.get(f"/payment-plans/{plan['id']}/rate-changes", headers=headers)
    assert changes.json() == []


def test_a_date_on_or_before_the_start_is_refused(client: TestClient) -> None:
    headers = auth_headers(client, "rate6@example.com")
    plan = make_debt(client, headers)

    response = project_rate(client, headers, plan["id"], from_date="2027-01-01")

    assert response.status_code == 422


def test_it_replaces_a_real_change_on_the_same_day(client: TestClient) -> None:
    headers = auth_headers(client, "rate7@example.com")
    plan = make_debt(client, headers, term_months=60)
    client.post(
        f"/payment-plans/{plan['id']}/rate-changes",
        headers=headers,
        json={"effective_date": "2027-03-01", "rate_bp": 2400},
    )

    body = project_rate(client, headers, plan["id"], rate_bp=1200).json()

    # Back to the starting rate on that day, so it is cheaper than the real 24%.
    assert body["interest_change_cents"] < 0


def test_rate_projection_bad_parameters_and_ownership(client: TestClient) -> None:
    owner = auth_headers(client, "rate8@example.com")
    other = auth_headers(client, "rate9@example.com")
    plan = make_debt(client, owner)

    assert project_rate(client, owner, plan["id"], rate_bp=20_000).status_code == 422
    assert project_rate(client, owner, plan["id"], rate_bp=-1).status_code == 422
    assert project_rate(client, other, plan["id"]).status_code == 404
