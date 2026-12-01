import jwt
from fastapi.testclient import TestClient

from app.config import settings


def register(client: TestClient, email: str, password: str = "longenough"):
    return client.post("/auth/register", json={"email": email, "password": password})


def login(client: TestClient, email: str, password: str = "longenough"):
    return client.post("/auth/login", data={"username": email, "password": password})


def test_register_creates_user(client: TestClient) -> None:
    response = register(client, "alice@example.com")

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "alice@example.com"
    assert body["is_active"] is True
    assert "id" in body
    assert "password" not in body
    assert "hashed_password" not in body


def test_register_lowercases_email(client: TestClient) -> None:
    response = register(client, "Alice@Example.com")

    assert response.status_code == 201
    assert response.json()["email"] == "alice@example.com"


def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    register(client, "alice@example.com")
    response = register(client, "alice@example.com")

    assert response.status_code == 409


def test_register_duplicate_email_ignores_case(client: TestClient) -> None:
    register(client, "alice@example.com")
    response = register(client, "ALICE@example.com")

    assert response.status_code == 409


def test_register_rejects_short_password(client: TestClient) -> None:
    response = register(client, "alice@example.com", password="short")

    assert response.status_code == 422


def test_login_returns_token_for_user(client: TestClient) -> None:
    user_id = register(client, "alice@example.com").json()["id"]

    response = login(client, "alice@example.com")

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    claims = jwt.decode(body["access_token"], settings.jwt_secret, algorithms=["HS256"])
    assert claims["sub"] == str(user_id)


def test_login_ignores_email_case(client: TestClient) -> None:
    register(client, "alice@example.com")

    assert login(client, "ALICE@example.com").status_code == 200


def test_login_wrong_password_returns_401(client: TestClient) -> None:
    register(client, "alice@example.com")

    assert login(client, "alice@example.com", "wrongpassword").status_code == 401


def test_login_unknown_email_returns_401(client: TestClient) -> None:
    assert login(client, "nobody@example.com").status_code == 401
