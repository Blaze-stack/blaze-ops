import hashlib
import hmac

from mesh_room_bridge.clients import ChainlogClient, MeshRelayClient, verify_mesh_message
from mesh_room_bridge.http import HttpResponse


class FakeTransport:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self.response


def test_mesh_client_builds_poll_request(monkeypatch):
    monkeypatch.setenv("MESH_TOKEN", "secret-value")
    transport = FakeTransport(HttpResponse(200, {"messages": [{"id": "m1", "text": "hello"}]}))
    client = MeshRelayClient("https://mesh.example.invalid/api", token_env="MESH_TOKEN", transport=transport)

    messages = client.list_room_messages("room/one", since="2026-01-01T00:00:00Z", limit=50)

    assert messages == [{"id": "m1", "text": "hello"}]
    method, url, kwargs = transport.calls[0]
    assert method == "GET"
    assert url == "https://mesh.example.invalid/api/rooms/room%2Fone/messages"
    assert kwargs["headers"]["Authorization"] == "Bearer secret-value"
    assert kwargs["params"] == {"since": "2026-01-01T00:00:00Z", "limit": 50}


def test_chainlog_client_builds_publish_request(monkeypatch):
    monkeypatch.setenv("CHAINLOG_TOKEN", "chainlog-secret")
    transport = FakeTransport(HttpResponse(202, {"ok": True}))
    client = ChainlogClient(
        "https://chainlog.example.invalid/api",
        token_env="CHAINLOG_TOKEN",
        ingest_path="/events",
        transport=transport,
    )

    result = client.publish_event({"id": "e1", "summary": "safe"})

    assert result == {"ok": True}
    method, url, kwargs = transport.calls[0]
    assert method == "POST"
    assert url == "https://chainlog.example.invalid/api/events"
    assert kwargs["headers"]["Authorization"] == "Bearer chainlog-secret"
    assert kwargs["json_body"]["id"] == "e1"


def test_verify_mesh_message_hash_and_signature():
    body = b"hello"
    claimed_hash = hashlib.sha256(body).hexdigest()
    signature = hmac.new(b"shared", body, hashlib.sha256).hexdigest()

    result = verify_mesh_message(
        {"text": "hello", "sha256": claimed_hash, "signature": signature},
        signature_secret="shared",
    )

    assert result.message_hash == claimed_hash
    assert result.hash_verified is True
    assert result.signature_verified is True
    assert result.reasons == ()


def test_verify_mesh_message_detects_hash_mismatch():
    result = verify_mesh_message({"text": "hello", "hash": "sha256:bad"})

    assert result.hash_verified is False
    assert "hash_mismatch" in result.reasons

