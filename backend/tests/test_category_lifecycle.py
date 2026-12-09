import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.category import Category

PASSWORD = "longenough"


def auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    response = client.post(
        "/auth/login", data={"username": email, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create(client: TestClient, headers: dict[str, str], name: str) -> int:
    response = client.post(
        "/categories",
        headers=headers,
        json={"name": name, "classification": "expense"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def add_child(db_session: Session, parent_id: int, name: str) -> int:
    """Nesting has no API until slice 2.3, so tests build it directly."""
    parent = db_session.get(Category, parent_id)
    assert parent is not None
    child = Category(
        user_id=parent.user_id,
        parent_id=parent_id,
        name=name,
        classification=parent.classification,
        icon="tag",
        colour="emerald",
    )
    db_session.add(child)
    db_session.commit()
    return child.id


def get_row(
    client: TestClient, headers: dict[str, str], category_id: int
) -> dict | None:
    rows = client.get("/categories", headers=headers).json()
    return next((row for row in rows if row["id"] == category_id), None)


def archive(client: TestClient, headers: dict[str, str], category_id: int):
    return client.post(f"/categories/{category_id}/archive", headers=headers)


def restore(client: TestClient, headers: dict[str, str], category_id: int):
    return client.post(f"/categories/{category_id}/restore", headers=headers)


def test_lifecycle_endpoints_require_login(client: TestClient) -> None:
    assert client.post("/categories/1/archive").status_code == 401
    assert client.post("/categories/1/restore").status_code == 401
    assert client.delete("/categories/1").status_code == 401


def test_archive_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create(client, headers, "Gym")

    response = archive(client, headers, category_id)

    assert response.status_code == 200
    assert response.json()["is_archived"] is True
    row = get_row(client, headers, category_id)
    assert row is not None
    assert row["is_archived"] is True


def test_archiving_twice_is_fine(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create(client, headers, "Gym")

    assert archive(client, headers, category_id).status_code == 200
    assert archive(client, headers, category_id).status_code == 200


def test_archive_cascades_to_descendants(
    client: TestClient, db_session: Session
) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create(client, headers, "Gym")
    child = add_child(db_session, parent, "Classes")
    grandchild = add_child(db_session, child, "Yoga")

    archive(client, headers, parent)

    for category_id in (parent, child, grandchild):
        row = get_row(client, headers, category_id)
        assert row is not None
        assert row["is_archived"] is True


def test_archive_leaves_other_categories_alone(
    client: TestClient, db_session: Session
) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create(client, headers, "Gym")
    pets = create(client, headers, "Pets")
    vet = add_child(db_session, pets, "Vet")

    archive(client, headers, gym)

    for category_id in (pets, vet):
        row = get_row(client, headers, category_id)
        assert row is not None
        assert row["is_archived"] is False


def test_restore_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create(client, headers, "Gym")
    archive(client, headers, category_id)

    response = restore(client, headers, category_id)

    assert response.status_code == 200
    assert response.json()["is_archived"] is False


def test_restore_cascades_to_descendants(
    client: TestClient, db_session: Session
) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create(client, headers, "Gym")
    child = add_child(db_session, parent, "Classes")
    archive(client, headers, parent)

    restore(client, headers, parent)

    for category_id in (parent, child):
        row = get_row(client, headers, category_id)
        assert row is not None
        assert row["is_archived"] is False


def test_cannot_restore_a_child_while_its_parent_is_archived(
    client: TestClient, db_session: Session
) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create(client, headers, "Gym")
    child = add_child(db_session, parent, "Classes")
    archive(client, headers, parent)

    response = restore(client, headers, child)

    assert response.status_code == 409
    assert "Restore the parent" in response.json()["detail"]
    row = get_row(client, headers, child)
    assert row is not None
    assert row["is_archived"] is True


def test_archived_name_stays_reserved(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create(client, headers, "Gym")
    archive(client, headers, category_id)

    response = client.post(
        "/categories",
        headers=headers,
        json={"name": "Gym", "classification": "expense"},
    )

    assert response.status_code == 409


def test_cannot_delete_an_active_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create(client, headers, "Gym")

    response = client.delete(f"/categories/{category_id}", headers=headers)

    assert response.status_code == 409
    assert get_row(client, headers, category_id) is not None


def test_delete_an_archived_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create(client, headers, "Gym")
    archive(client, headers, category_id)

    response = client.delete(f"/categories/{category_id}", headers=headers)

    assert response.status_code == 204
    assert get_row(client, headers, category_id) is None


def test_cannot_delete_a_category_that_has_children(
    client: TestClient, db_session: Session
) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create(client, headers, "Gym")
    child = add_child(db_session, parent, "Classes")
    archive(client, headers, parent)

    response = client.delete(f"/categories/{parent}", headers=headers)

    assert response.status_code == 409
    assert get_row(client, headers, parent) is not None
    assert get_row(client, headers, child) is not None


def test_children_can_be_deleted_before_their_parent(
    client: TestClient, db_session: Session
) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create(client, headers, "Gym")
    child = add_child(db_session, parent, "Classes")
    archive(client, headers, parent)

    assert client.delete(f"/categories/{child}", headers=headers).status_code == 204
    assert client.delete(f"/categories/{parent}", headers=headers).status_code == 204


def test_a_deleted_name_can_be_used_again(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create(client, headers, "Gym")
    archive(client, headers, category_id)
    client.delete(f"/categories/{category_id}", headers=headers)

    response = client.post(
        "/categories",
        headers=headers,
        json={"name": "Gym", "classification": "expense"},
    )

    assert response.status_code == 201


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/categories/999999/archive"),
        ("POST", "/categories/999999/restore"),
        ("DELETE", "/categories/999999"),
    ],
)
def test_unknown_category_returns_404(
    client: TestClient, method: str, path: str
) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert client.request(method, path, headers=headers).status_code == 404


def test_user_cannot_archive_restore_or_delete_someone_elses_category(
    client: TestClient,
) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    active = create(client, alice, "Pets")
    archived = create(client, alice, "Gym")
    archive(client, alice, archived)

    assert archive(client, bob, active).status_code == 404
    assert restore(client, bob, archived).status_code == 404
    assert client.delete(f"/categories/{archived}", headers=bob).status_code == 404

    active_row = get_row(client, alice, active)
    archived_row = get_row(client, alice, archived)
    assert active_row is not None
    assert active_row["is_archived"] is False
    assert archived_row is not None
    assert archived_row["is_archived"] is True
