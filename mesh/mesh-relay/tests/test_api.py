import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("MESH_RELAY_DATABASE_URL", f"sqlite:///{tmp_path / 'relay.db'}")
    monkeypatch.delenv("MESH_RELAY_POST_SHARED_SECRET", raising=False)
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "mesh-relay"}


def test_post_list_and_verify_messages(client):
    posted = client.post(
        "/rooms/general/messages",
        json={"sender": "alice", "content": "hello mesh"},
    )

    assert posted.status_code == 201
    body = posted.json()
    assert body["sequence"] == 1
    assert body["room"] == "general"
    assert body["sender"] == "alice"
    assert body["content"] == "hello mesh"
    assert len(body["content_hash"]) == 64
    assert len(body["message_hash"]) == 64

    listed = client.get("/rooms/general/messages")
    assert listed.status_code == 200
    assert listed.json()["messages"][0]["content"] == "hello mesh"

    verified = client.get("/rooms/general/verify")
    assert verified.status_code == 200
    assert verified.json()["valid"] is True
    assert verified.json()["checked"] == 1


def test_post_secret_is_optional_but_enforced_when_configured(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("MESH_RELAY_DATABASE_URL", f"sqlite:///{tmp_path / 'secret.db'}")
    monkeypatch.setenv("MESH_RELAY_POST_SHARED_SECRET", "change-me")

    with TestClient(app) as secret_client:
        denied = secret_client.post(
            "/rooms/general/messages",
            json={"sender": "alice", "content": "secret"},
        )
        allowed = secret_client.post(
            "/rooms/general/messages",
            headers={"Authorization": "Bearer change-me"},
            json={"sender": "alice", "content": "secret"},
        )
        public_read = secret_client.get("/rooms/general/messages")

    get_settings.cache_clear()

    assert denied.status_code == 401
    assert allowed.status_code == 201
    assert public_read.status_code == 200
    assert len(public_read.json()["messages"]) == 1


def test_websocket_receives_posted_room_message(client):
    with client.websocket_connect("/rooms/general/ws") as websocket:
        response = client.post(
            "/rooms/general/messages",
            json={"sender": "alice", "content": "over ws"},
        )
        payload = websocket.receive_json()

    assert response.status_code == 201
    assert payload["type"] == "message"
    assert payload["message"]["content"] == "over ws"
