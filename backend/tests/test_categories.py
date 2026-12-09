from typing import get_args

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.category import Category, Classification
from app.models.user import User
from app.schemas.category import ColourKey, IconKey
from app.services.categories import DEFAULT_CATEGORIES, create_default_categories

PASSWORD = "longenough"
TOTAL_DEFAULTS = sum(len(items) for items in DEFAULT_CATEGORIES.values())


def auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    response = client.post(
        "/auth/login", data={"username": email, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create(
    client: TestClient,
    headers: dict[str, str],
    name: str,
    classification: str = "expense",
    **extra: str,
):
    return client.post(
        "/categories",
        headers=headers,
        json={"name": name, "classification": classification, **extra},
    )


def test_endpoints_require_login(client: TestClient) -> None:
    assert client.get("/categories").status_code == 401
    body = {"name": "Gym", "classification": "expense"}
    assert client.post("/categories", json=body).status_code == 401
    assert client.patch("/categories/1", json={"name": "Gym"}).status_code == 401


def test_new_user_gets_default_categories(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    body = client.get("/categories", headers=headers).json()

    assert len(body) == TOTAL_DEFAULTS
    assert all(item["is_default"] for item in body)
    assert {item["classification"] for item in body} == {
        "income",
        "expense",
        "debt",
        "investment",
    }
    expense_names = {i["name"] for i in body if i["classification"] == "expense"}
    assert "Groceries" in expense_names


def test_default_icons_and_colours_are_valid_keys() -> None:
    icons = set(get_args(IconKey))
    colours = set(get_args(ColourKey))
    for items in DEFAULT_CATEGORIES.values():
        for name, icon, colour in items:
            assert icon in icons, name
            assert colour in colours, name


def test_provisioning_defaults_twice_adds_nothing(
    client: TestClient, db_session: Session
) -> None:
    auth_headers(client, "alice@example.com")
    user = db_session.scalar(select(User).where(User.email == "alice@example.com"))
    assert user is not None

    assert create_default_categories(db_session, user.id) == 0

    count = db_session.scalar(
        select(func.count()).select_from(Category).where(Category.user_id == user.id)
    )
    assert count == TOTAL_DEFAULTS


def test_create_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    response = create(
        client, headers, "  Gym membership  ", icon="heart", colour="rose"
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Gym membership"
    assert body["classification"] == "expense"
    assert body["icon"] == "heart"
    assert body["colour"] == "rose"
    assert body["parent_id"] is None
    assert body["is_default"] is False
    assert body["is_archived"] is False
    names = [c["name"] for c in client.get("/categories", headers=headers).json()]
    assert "Gym membership" in names


def test_create_appends_to_the_end_of_its_section(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    first = create(client, headers, "Gym").json()
    second = create(client, headers, "Pets").json()

    assert first["sort_order"] == len(DEFAULT_CATEGORIES[Classification.EXPENSE])
    assert second["sort_order"] == first["sort_order"] + 1


def test_duplicate_name_in_same_section_returns_409(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    assert create(client, headers, "Gym").status_code == 201

    assert create(client, headers, "GYM").status_code == 409


def test_name_clashing_with_a_default_returns_409(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert create(client, headers, "groceries").status_code == 409


def test_same_name_in_another_section_is_allowed(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    # "Interest" is a default Income category, so this is a different section.
    assert (
        create(client, headers, "Interest", classification="expense").status_code == 201
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "   ", "classification": "expense"},
        {"name": "x" * 101, "classification": "expense"},
        {"name": "Gym", "classification": "savings"},
        {"name": "Gym", "classification": "expense", "icon": "rocket"},
        {"name": "Gym", "classification": "expense", "colour": "pink"},
        {"classification": "expense"},
    ],
)
def test_create_rejects_invalid_input(
    client: TestClient, payload: dict[str, str]
) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert client.post("/categories", headers=headers, json=payload).status_code == 422


def test_rename_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    created = create(client, headers, "Gym").json()

    response = client.patch(
        f"/categories/{created['id']}", headers=headers, json={"name": " Fitness "}
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Fitness"


def test_rename_to_an_existing_name_returns_409(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create(client, headers, "Gym").json()
    create(client, headers, "Pets")

    response = client.patch(
        f"/categories/{gym['id']}", headers=headers, json={"name": "pets"}
    )

    assert response.status_code == 409


def test_rename_can_change_only_the_case(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create(client, headers, "Gym").json()

    response = client.patch(
        f"/categories/{gym['id']}", headers=headers, json={"name": "GYM"}
    )

    assert response.status_code == 200
    assert response.json()["name"] == "GYM"


def test_rename_unknown_category_returns_404(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    response = client.patch("/categories/999999", headers=headers, json={"name": "X"})

    assert response.status_code == 404


def test_users_only_see_their_own_categories(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    create(client, alice, "Alice only")

    alice_rows = client.get("/categories", headers=alice).json()
    bob_rows = client.get("/categories", headers=bob).json()

    assert "Alice only" in {row["name"] for row in alice_rows}
    assert "Alice only" not in {row["name"] for row in bob_rows}
    assert {row["id"] for row in alice_rows}.isdisjoint({row["id"] for row in bob_rows})


def test_user_cannot_rename_someone_elses_category(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    created = create(client, alice, "Gym").json()

    response = client.patch(
        f"/categories/{created['id']}", headers=bob, json={"name": "Hacked"}
    )

    assert response.status_code == 404
    names = {row["name"] for row in client.get("/categories", headers=alice).json()}
    assert "Gym" in names
    assert "Hacked" not in names


def test_two_users_can_use_the_same_custom_name(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")

    assert create(client, alice, "Gym").status_code == 201
    assert create(client, bob, "Gym").status_code == 201
