# backend/tests/test_transaction_changes.py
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
    client: TestClient, headers: dict[str, str], name: str = "Gym"
) -> int:
    response = client.post(
        "/categories", headers=headers, json={"name": name, "classification": "expense"}
    )
    return response.json()["id"]


def add(client: TestClient, headers: dict[str, str], **overrides) -> dict:
    body = {
        "amount_cents": -12550,
        "occurred_on": "2026-12-01",
        "description": "Groceries",
        **overrides,
    }
    return client.post("/transactions", headers=headers, json=body).json()


def patch(client: TestClient, headers: dict[str, str], transaction_id: int, body: dict):
    return client.patch(f"/transactions/{transaction_id}", headers=headers, json=body)


def test_endpoints_require_login(client: TestClient) -> None:
    assert client.patch("/transactions/1", json={"description": "x"}).status_code == 401
    assert client.delete("/transactions/1").status_code == 401


def test_change_every_field(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    created = add(client, headers)

    response = patch(
        client,
        headers,
        created["id"],
        {
            "amount_cents": -9900,
            "occurred_on": "2026-12-03",
            "description": "  Weekly shop ",
            "category_id": category_id,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["amount_cents"] == -9900
    assert body["occurred_on"] == "2026-12-03"
    assert body["description"] == "Weekly shop"
    assert body["category_id"] == category_id


def test_unsent_fields_are_left_alone(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    created = add(client, headers, category_id=category_id)

    body = patch(client, headers, created["id"], {"description": "Renamed"}).json()

    assert body["description"] == "Renamed"
    assert body["amount_cents"] == created["amount_cents"]
    assert body["occurred_on"] == created["occurred_on"]
    assert body["category_id"] == category_id


def test_null_category_makes_it_uncategorised(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    created = add(client, headers, category_id=category_id)

    body = patch(client, headers, created["id"], {"category_id": None}).json()

    assert body["category_id"] is None


def test_change_persists(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = add(client, headers)
    patch(client, headers, created["id"], {"amount_cents": 500})

    stored = client.get(f"/transactions/{created['id']}", headers=headers).json()

    assert stored["amount_cents"] == 500


def test_a_sign_can_be_flipped(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = add(client, headers, amount_cents=-4000)

    body = patch(client, headers, created["id"], {"amount_cents": 4000}).json()

    assert body["amount_cents"] == 4000


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"amount_cents": 0},
        {"amount_cents": None},
        {"amount_cents": 1.5},
        {"amount_cents": 100_000_000_001},
        {"description": ""},
        {"description": "   "},
        {"description": None},
        {"occurred_on": None},
        {"occurred_on": "2026-13-01"},
    ],
)
def test_invalid_changes_are_rejected(client: TestClient, body: dict) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = add(client, headers)

    assert patch(client, headers, created["id"], body).status_code == 422
    unchanged = client.get(f"/transactions/{created['id']}", headers=headers).json()
    assert unchanged == created


def test_cannot_move_to_another_users_category(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    bobs_category = create_category(client, bob)
    created = add(client, alice)

    response = patch(client, alice, created["id"], {"category_id": bobs_category})

    assert response.status_code == 404


def test_cannot_move_to_an_unknown_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = add(client, headers)

    assert (
        patch(client, headers, created["id"], {"category_id": 99999}).status_code == 404
    )


def test_cannot_move_to_an_archived_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    client.post(f"/categories/{category_id}/archive", headers=headers)
    created = add(client, headers)

    response = patch(client, headers, created["id"], {"category_id": category_id})

    assert response.status_code == 409


def test_can_edit_a_transaction_whose_category_was_archived(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    created = add(client, headers, category_id=category_id)
    client.post(f"/categories/{category_id}/archive", headers=headers)

    # Not touching the category: fine.
    assert (
        patch(client, headers, created["id"], {"description": "Fixed"}).status_code
        == 200
    )
    # Sending the same category it already has: also fine.
    same = patch(client, headers, created["id"], {"category_id": category_id})
    assert same.status_code == 200
    # Moving it out of the archived category is allowed too.
    assert (
        patch(client, headers, created["id"], {"category_id": None}).status_code == 200
    )


def test_cannot_edit_another_users_transaction(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    created = add(client, alice)

    response = patch(client, bob, created["id"], {"description": "Hacked"})

    assert response.status_code == 404
    unchanged = client.get(f"/transactions/{created['id']}", headers=alice).json()
    assert unchanged["description"] == "Groceries"


def test_edit_unknown_transaction_is_404(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert patch(client, headers, 99999, {"description": "x"}).status_code == 404


def test_delete_a_transaction(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = add(client, headers)

    response = client.delete(f"/transactions/{created['id']}", headers=headers)

    assert response.status_code == 204
    assert (
        client.get(f"/transactions/{created['id']}", headers=headers).status_code == 404
    )
    assert client.get("/transactions", headers=headers).json()["items"] == []


def test_delete_leaves_the_category_alone(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    created = add(client, headers, category_id=category_id)

    client.delete(f"/transactions/{created['id']}", headers=headers)

    names = [c["id"] for c in client.get("/categories", headers=headers).json()]
    assert category_id in names


def test_delete_only_removes_the_one_transaction(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    keep = add(client, headers, description="keep")
    remove = add(client, headers, description="remove")

    client.delete(f"/transactions/{remove['id']}", headers=headers)

    remaining = client.get("/transactions", headers=headers).json()["items"]
    assert [item["id"] for item in remaining] == [keep["id"]]


def test_cannot_delete_another_users_transaction(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    created = add(client, alice)

    assert (
        client.delete(f"/transactions/{created['id']}", headers=bob).status_code == 404
    )
    assert (
        client.get(f"/transactions/{created['id']}", headers=alice).status_code == 200
    )


def test_delete_twice_is_404(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = add(client, headers)
    client.delete(f"/transactions/{created['id']}", headers=headers)

    assert (
        client.delete(f"/transactions/{created['id']}", headers=headers).status_code
        == 404
    )


def test_category_can_be_deleted_after_its_transactions_are(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)
    created = add(client, headers, category_id=category_id)
    client.post(f"/categories/{category_id}/archive", headers=headers)
    assert (
        client.delete(f"/categories/{category_id}", headers=headers).status_code == 409
    )

    client.delete(f"/transactions/{created['id']}", headers=headers)

    assert (
        client.delete(f"/categories/{category_id}", headers=headers).status_code == 204
    )
