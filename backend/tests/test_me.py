# backend/tests/test_me.py
from datetime import timedelta

from fastapi.testclient import TestClient

from app.security import create_access_token


def auth_header(client: TestClient, email: str = "alice@example.com") -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": "longenough"})
    response = client.post(
        "/auth/login", data={"username": email, "password": "longenough"}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_me_returns_current_user(client: TestClient) -> None:
    response = client.get("/auth/me", headers=auth_header(client))

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "alice@example.com"
    assert "hashed_password" not in body


def test_me_without_token_returns_401(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401


def test_me_with_garbage_token_returns_401(client: TestClient) -> None:
    response = client.get("/auth/me", headers={"Authorization": "Bearer not.a.token"})

    assert response.status_code == 401


def test_me_with_expired_token_returns_401(client: TestClient) -> None:
    token = create_access_token("1", expires_delta=timedelta(minutes=-1))

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_me_with_token_for_missing_user_returns_401(client: TestClient) -> None:
    token = create_access_token("999999")

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
