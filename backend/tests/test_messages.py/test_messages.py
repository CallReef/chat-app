"""Tests for the messaging endpoints."""

import os

import pytest


@pytest.fixture()
def redis_available():
    """Skip the messaging tests when no Redis server can be reached."""
    redis = pytest.importorskip("redis")
    client = redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379"))
    try:
        client.ping()
    except Exception as exc:  # pragma: no cover - depends on the environment
        pytest.skip(f"Redis is not reachable: {exc}")
    return client


def _unread_count(client, headers):
    return client.get("/messages/unread-count", headers=headers).json()["unread_count"]


def test_send_message_returns_the_stored_message(
    client, sender, recipient, redis_available
):
    response = client.post(
        "/messages/",
        json={"content": "Hello from the test suite", "receiver_id": recipient["id"]},
        headers=sender["headers"],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["content"] == "Hello from the test suite"
    assert body["sender_id"] == sender["id"]
    assert body["receiver_id"] == recipient["id"]
    assert body["sender"]["username"] == sender["username"]
    assert body["receiver"]["username"] == recipient["username"]


def test_send_message_to_an_unknown_receiver_returns_404(
    client, sender, redis_available
):
    response = client.post(
        "/messages/",
        json={"content": "Nobody is listening", "receiver_id": 999999},
        headers=sender["headers"],
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Receiver not found"


def test_conversation_history_contains_the_message(
    client, sender, recipient, redis_available
):
    content = "A message that has to show up in the history"
    client.post(
        "/messages/",
        json={"content": content, "receiver_id": recipient["id"]},
        headers=sender["headers"],
    )

    response = client.get(
        f"/messages/conversation/{recipient['id']}", headers=sender["headers"]
    )

    assert response.status_code == 200
    contents = [message["content"] for message in response.json()]
    assert content in contents


def test_unread_count_tracks_incoming_messages(
    client, sender, recipient, redis_available
):
    before = _unread_count(client, recipient["headers"])

    client.post(
        "/messages/",
        json={"content": "Unread message", "receiver_id": recipient["id"]},
        headers=sender["headers"],
    )

    assert _unread_count(client, recipient["headers"]) == before + 1


def test_marking_a_message_as_read_clears_the_unread_count(
    client, sender, recipient, redis_available
):
    sent = client.post(
        "/messages/",
        json={"content": "Read me", "receiver_id": recipient["id"]},
        headers=sender["headers"],
    )
    assert sent.status_code == 200
    message_id = sent.json()["id"]
    before = _unread_count(client, recipient["headers"])

    response = client.put(
        f"/messages/{message_id}/read", headers=recipient["headers"]
    )

    assert response.status_code == 200
    assert _unread_count(client, recipient["headers"]) == before - 1
