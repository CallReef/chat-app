"""Shared pytest fixtures for the chat-app backend test suite.

The suite runs against an isolated SQLite database so a test run can never
touch developer data.  The environment has to be configured *before* the
application modules are imported, because ``config.settings`` is evaluated at
import time.
"""

import os
import sys
from pathlib import Path
from uuid import uuid4

import pytest

# Make the backend modules importable when pytest is started from backend/.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Point the application at the test database before it is imported.
os.environ["DATABASE_URL"] = f"sqlite:///{BACKEND_DIR / 'test_chat_app.db'}"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ.setdefault("REDIS_URL", "redis://localhost:6379")

from fastapi.testclient import TestClient  # noqa: E402

from database import Base, engine  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _database():
    """Create the schema for the session and tear it down afterwards."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    db_file = BACKEND_DIR / "test_chat_app.db"
    if db_file.exists():
        db_file.unlink()


@pytest.fixture()
def client():
    """A test client bound to the chat-app ASGI application."""
    with TestClient(app) as test_client:
        yield test_client


def _register(client, prefix):
    """Register a user and return its id, credentials and auth header."""
    username = f"{prefix}_{uuid4().hex[:8]}"
    payload = {
        "username": username,
        "email": f"{username}@example.com",
        "password": "password123",
    }
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()

    token_response = client.post(
        "/auth/login",
        json={"username": username, "password": payload["password"]},
    )
    assert token_response.status_code == 200, token_response.text
    token = token_response.json()["access_token"]

    return {
        "id": body["id"],
        "username": username,
        "password": payload["password"],
        "headers": {"Authorization": f"Bearer {token}"},
    }


@pytest.fixture()
def sender(client):
    """A registered user that sends messages."""
    return _register(client, "sender")


@pytest.fixture()
def recipient(client):
    """A second registered user that receives messages."""
    return _register(client, "recipient")
