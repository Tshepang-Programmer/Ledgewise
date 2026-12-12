# backend/tests/test_category_delete_transactions.py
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
    name: str = "Gym",
    archived: bool = True,
) -> int:
    category_id = client.post(
        "/categories", headers=headers, json={"name": name, "classification": "expense"}
    ).json()["id"]
    if archived:
        client.post(f"/categories/{category_id}/archive", headers=headers)
    return category_id


def add(
    client: TestClient, headers: dict[str, str], category_id: int | None, **extra
) -> dict:
    body = {
        "amount_cents": -1000,
        "occurred_on": "2026-12-01",
        "description": "Item",
        "category_id": category_id,
        **extra,
    }
    # A category must be active to receive a transaction, so callers add first
    # and archive afterwards.
    return client.post("/transactions", headers=headers, json=body).json()


def category_with_transactions(
    client: TestClient, headers: dict[str, str], count: int = 2
) -> int:
    category_id = create_category(client, headers, archived=False)
    for number in range(count):
        add(client, headers, category_id, description=f"tx {number}")
    client.post(f"/categories/{category_id}/archive", headers=headers)
    return category_id


def all_transactions(client: TestClient, headers: dict[str, str]) -> list[dict]:
    return client.get("/transactions", headers=headers, params={"limit": 200}).json()[
        "items"
    ]


def category_ids(client: TestClient, headers: dict[str, str]) -> list[int]:
    return [item["id"] for item in client.get("/categories", headers=headers).json()]


# --- impact --------------------------------------------------------------


def test_impact_requires_login(client: TestClient) -> None:
    assert client.get("/categories/1/impact").status_code == 401


def test_impact_counts_the_transactions(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = category_with_transactions(client, headers, count=3)

    response = client.get(f"/categories/{category_id}/impact", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"transaction_count": 3}


def test_impact_is_zero_for_an_empty_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)

    assert client.get(f"/categories/{category_id}/impact", headers=headers).json() == {
        "transaction_count": 0
    }


def test_impact_only_counts_this_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    target = category_with_transactions(client, headers, count=2)
    other = create_category(client, headers, name="Other", archived=False)
    add(client, headers, other)

    assert client.get(f"/categories/{target}/impact", headers=headers).json() == {
        "transaction_count": 2
    }


def test_impact_of_unknown_or_foreign_category_is_404(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    alices = category_with_transactions(client, alice)

    assert client.get("/categories/99999/impact", headers=alice).status_code == 404
    assert client.get(f"/categories/{alices}/impact", headers=bob).status_code == 404


# --- delete: the choice is required --------------------------------------


def test_delete_without_a_choice_is_refused_and_changes_nothing(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = category_with_transactions(client, headers, count=2)

    response = client.delete(f"/categories/{category_id}", headers=headers)

    assert response.status_code == 409
    assert "2 transactions" in response.json()["detail"]
    assert category_id in category_ids(client, headers)
    assert [t["category_id"] for t in all_transactions(client, headers)] == [
        category_id
    ] * 2


def test_the_message_uses_the_singular_for_one_transaction(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = category_with_transactions(client, headers, count=1)

    detail = client.delete(f"/categories/{category_id}", headers=headers).json()[
        "detail"
    ]

    assert "1 transaction." in detail


def test_an_unknown_choice_is_rejected(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = category_with_transactions(client, headers)

    response = client.delete(
        f"/categories/{category_id}", headers=headers, params={"transactions": "maybe"}
    )

    assert response.status_code == 422
    assert category_id in category_ids(client, headers)


# --- delete: keep --------------------------------------------------------


def test_keep_uncategorises_the_transactions_and_deletes_the_category(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = category_with_transactions(client, headers, count=2)

    response = client.delete(
        f"/categories/{category_id}", headers=headers, params={"transactions": "keep"}
    )

    assert response.status_code == 204
    assert category_id not in category_ids(client, headers)
    kept = all_transactions(client, headers)
    assert len(kept) == 2
    assert all(t["category_id"] is None for t in kept)


def test_keep_leaves_amounts_dates_and_descriptions_alone(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers, archived=False)
    created = add(
        client, headers, category_id, amount_cents=-4321, description="Keep me"
    )
    client.post(f"/categories/{category_id}/archive", headers=headers)

    client.delete(
        f"/categories/{category_id}", headers=headers, params={"transactions": "keep"}
    )

    after = client.get(f"/transactions/{created['id']}", headers=headers).json()
    assert after["amount_cents"] == -4321
    assert after["description"] == "Keep me"
    assert after["occurred_on"] == created["occurred_on"]


# --- delete: delete ------------------------------------------------------


def test_delete_removes_the_transactions_and_the_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = category_with_transactions(client, headers, count=3)

    response = client.delete(
        f"/categories/{category_id}", headers=headers, params={"transactions": "delete"}
    )

    assert response.status_code == 204
    assert category_id not in category_ids(client, headers)
    assert all_transactions(client, headers) == []


def test_delete_only_removes_that_categorys_transactions(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    target = category_with_transactions(client, headers, count=2)
    other = create_category(client, headers, name="Other", archived=False)
    add(client, headers, other, description="in other")
    add(client, headers, None, description="uncategorised")

    client.delete(
        f"/categories/{target}", headers=headers, params={"transactions": "delete"}
    )

    remaining = sorted(t["description"] for t in all_transactions(client, headers))
    assert remaining == ["in other", "uncategorised"]


def test_delete_never_touches_another_users_transactions(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    alices = category_with_transactions(client, alice, count=2)
    bobs = create_category(client, bob, archived=False)
    add(client, bob, bobs, description="bob's")

    client.delete(
        f"/categories/{alices}", headers=alice, params={"transactions": "delete"}
    )

    assert [t["description"] for t in all_transactions(client, bob)] == ["bob's"]


# --- delete: other rules still apply -------------------------------------


@pytest.mark.parametrize("choice", ["keep", "delete"])
def test_choice_is_ignored_when_there_are_no_transactions(
    client: TestClient, choice: str
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers)

    response = client.delete(
        f"/categories/{category_id}", headers=headers, params={"transactions": choice}
    )

    assert response.status_code == 204


@pytest.mark.parametrize("choice", ["keep", "delete"])
def test_an_active_category_cannot_be_deleted_whatever_the_choice(
    client: TestClient, choice: str
) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_category(client, headers, archived=False)
    add(client, headers, category_id)

    response = client.delete(
        f"/categories/{category_id}", headers=headers, params={"transactions": choice}
    )

    assert response.status_code == 409
    assert [t["category_id"] for t in all_transactions(client, headers)] == [
        category_id
    ]


def test_a_parent_with_subcategories_still_cannot_be_deleted(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_category(client, headers, name="Parent", archived=False)
    child = client.post(
        "/categories", headers=headers, json={"name": "Child", "parent_id": parent}
    ).json()["id"]
    add(client, headers, child)
    client.post(f"/categories/{parent}/archive", headers=headers)

    response = client.delete(
        f"/categories/{parent}", headers=headers, params={"transactions": "delete"}
    )

    assert response.status_code == 409
    assert len(all_transactions(client, headers)) == 1


def test_another_user_cannot_delete_the_category_or_its_transactions(
    client: TestClient,
) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    category_id = category_with_transactions(client, alice, count=2)

    response = client.delete(
        f"/categories/{category_id}", headers=bob, params={"transactions": "delete"}
    )

    assert response.status_code == 404
    assert category_id in category_ids(client, alice)
    assert len(all_transactions(client, alice)) == 2


def test_after_keep_the_category_name_can_be_reused(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = category_with_transactions(client, headers)
    client.delete(
        f"/categories/{category_id}", headers=headers, params={"transactions": "keep"}
    )

    response = client.post(
        "/categories",
        headers=headers,
        json={"name": "Gym", "classification": "expense"},
    )

    assert response.status_code == 201
