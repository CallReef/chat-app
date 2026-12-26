"""Tests for the authentication endpoints."""


def test_register_returns_the_new_user(client):
    payload = {
        "username": "new_user",
        "email": "new_user@example.com",
        "password": "password123",
    }

    response = client.post("/auth/register", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["username"] == payload["username"]
    assert body["email"] == payload["email"]
    assert body["is_online"] is False
    assert "id" in body
    # Credentials must never be echoed back to the client.
    assert "password" not in body
    assert "hashed_password" not in body


def test_register_duplicate_username_is_rejected(client):
    payload = {
        "username": "duplicate_user",
        "email": "duplicate_user@example.com",
        "password": "password123",
    }
    client.post("/auth/register", json=payload)

    response = client.post("/auth/register", json=payload)

    assert response.status_code == 400
    assert "already registered" in response.json()["detail"]


def test_login_returns_an_access_token(client):
    client.post(
        "/auth/register",
        json={
            "username": "login_user",
            "email": "login_user@example.com",
            "password": "password123",
        },
    )

    response = client.post(
        "/auth/login",
        json={"username": "login_user", "password": "password123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_with_a_wrong_password_is_unauthorized(client):
    client.post(
        "/auth/register",
        json={
            "username": "wrong_pw_user",
            "email": "wrong_pw_user@example.com",
            "password": "password123",
        },
    )

    response = client.post(
        "/auth/login",
        json={"username": "wrong_pw_user", "password": "not-the-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"


def test_protected_route_rejects_anonymous_requests(client):
    response = client.get("/users/")

    # FastAPI's HTTPBearer answers 403 without a header and 401 for a bad token.
    assert response.status_code in (401, 403)


def test_protected_route_accepts_a_valid_token(client, sender):
    response = client.get("/users/", headers=sender["headers"])

    assert response.status_code == 200
    usernames = [user["username"] for user in response.json()]
    assert sender["username"] not in usernames  # the list excludes the caller
