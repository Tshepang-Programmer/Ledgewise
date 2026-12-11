# backend/tests/test_transactions.py
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.transaction import Transaction

PASSWORD = "longenough"


def auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    response = client.post(
        "/auth/login", data={"username": email, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_category(
    client: TestClient, headers: dict[str, str], name: str = "Gym"
) -> int:
    response = client.post(
        "/categories", headers=headers, json={"name": name, "classification": "expense"}
    )
    return response.json()["id"]


def add(client: TestClient, headers: dict[str, str], **overrides):
    body = {
        "amount_cents": -12550,
        "occurred_on": "2026-12-01",
        "description": "Groceries",
        **overrides,
    }
    return client.post("/transactions", headers=headers, json=body)


def test_endpoints_require_login(client: TestClient) -> None:
    assert client.get("/transactions").status_code == 401
    assert client.get("/transactions/1").status_code == 401
    body = {"amount_cents": -100, "occurred_on": "2026-12-01", "description": "x"}
    assert client.post("/transactions", json=body).status_code == 401


def test_create_uncategorised_transaction(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    response = add(client, headers)

    assert response.status_code == 201
    body = response.json()
    assert body["amount_cents"] == -12550
    assert body["occurred_on"] == "2026-12-01"
    assert body["description"] == "Groceries"
    assert body["category_id"] is None
    assert "user_id" not in body


def test_create_with_own_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)

    response = add(client, headers, category_id=category_id)

    assert response.status_code == 201
    assert response.json()["category_id"] == category_id


def test_income_is_a_positive_amount(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    response = add(client, headers, amount_cents=2500000, description="Salary")

    assert response.status_code == 201
    assert response.json()["amount_cents"] == 2500000


def test_description_is_trimmed(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    response = add(client, headers, description="  Coffee  ")

    assert response.json()["description"] == "Coffee"


@pytest.mark.parametrize(
    "overrides",
    [
        {"amount_cents": 0},
        {"amount_cents": 12.5},
        {"amount_cents": "12.50"},
        {"amount_cents": 100_000_000_001},
        {"amount_cents": -100_000_000_001},
        {"description": ""},
        {"description": "   "},
        {"description": "x" * 256},
        {"occurred_on": "not-a-date"},
        {"occurred_on": "2026-02-30"},
    ],
)
def test_invalid_input_is_rejected(client: TestClient, overrides: dict) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert add(client, headers, **overrides).status_code == 422


def test_missing_fields_are_rejected(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    for missing in ("amount_cents", "occurred_on", "description"):
        body = {"amount_cents": -100, "occurred_on": "2026-12-01", "description": "x"}
        del body[missing]
        assert (
            client.post("/transactions", headers=headers, json=body).status_code == 422
        )


def test_list_is_newest_first(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    add(client, headers, occurred_on="2026-12-01", description="older")
    add(client, headers, occurred_on="2026-12-05", description="newest")
    add(client, headers, occurred_on="2026-12-01", description="older, added later")

    names = [
        item["description"]
        for item in client.get("/transactions", headers=headers).json()["items"]
    ]

    assert names == ["newest", "older, added later", "older"]


def test_list_is_empty_for_a_new_user(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert client.get("/transactions", headers=headers).json()["items"] == []


def test_read_one_transaction(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = add(client, headers).json()

    response = client.get(f"/transactions/{created['id']}", headers=headers)

    assert response.status_code == 200
    assert response.json() == created


def test_unknown_transaction_is_404(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert client.get("/transactions/99999", headers=headers).status_code == 404


def test_cannot_see_another_users_transactions(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    transaction_id = add(client, alice).json()["id"]

    assert client.get("/transactions", headers=bob).json()["items"] == []
    assert client.get(f"/transactions/{transaction_id}", headers=bob).status_code == 404
    # Alice still sees her own.
    assert len(client.get("/transactions", headers=alice).json()["items"]) == 1


def test_cannot_use_another_users_category(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    alices_category = create_category(client, alice)

    response = add(client, bob, category_id=alices_category)

    assert response.status_code == 404
    assert client.get("/transactions", headers=bob).json()["items"] == []


def test_unknown_category_is_404(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert add(client, headers, category_id=99999).status_code == 404


def test_cannot_use_an_archived_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    client.post(f"/categories/{category_id}/archive", headers=headers)

    response = add(client, headers, category_id=category_id)

    assert response.status_code == 409
    assert client.get("/transactions", headers=headers).json()["items"] == []


def test_category_with_transactions_cannot_be_deleted_yet(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    transaction_id = add(client, headers, category_id=category_id).json()["id"]
    client.post(f"/categories/{category_id}/archive", headers=headers)

    response = client.delete(f"/categories/{category_id}", headers=headers)

    assert response.status_code == 409
    # Nothing was lost: the transaction is still linked.
    kept = client.get(f"/transactions/{transaction_id}", headers=headers).json()
    assert kept["category_id"] == category_id


def test_amount_is_stored_as_integer_cents(
    client: TestClient, db_session: Session
) -> None:
    headers = auth_headers(client, "alice@example.com")
    add(client, headers, amount_cents=-199)

    stored = db_session.scalars(select(Transaction)).one()

    assert stored.amount_cents == -199
    assert isinstance(stored.amount_cents, int)
