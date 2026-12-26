import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from mesh_relay_client.client import MeshRelayClient, MeshRelayError


class FakeRelayHandler(BaseHTTPRequestHandler):
    requests = []

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        payload = json.loads(body.decode("utf-8"))
        self.__class__.requests.append(
            {
                "method": "POST",
                "path": self.path,
                "secret": self.headers.get("X-Mesh-Relay-Secret"),
                "payload": payload,
            }
        )
        self.send_json(
            201,
            {
                "sequence": 1,
                "timestamp": "2026-06-18T00:00:00.000Z",
                "room": "general",
                "sender": payload["sender"],
                "content": payload["content"],
                "content_hash": "a" * 64,
                "previous_hash": "0" * 64,
                "message_hash": "b" * 64,
            },
        )

    def do_GET(self):
        self.__class__.requests.append({"method": "GET", "path": self.path})
        if self.path.startswith("/rooms/general/messages"):
            self.send_json(
                200,
                {
                    "room": "general",
                    "messages": [
                        {
                            "sequence": 1,
                            "timestamp": "2026-06-18T00:00:00.000Z",
                            "room": "general",
                            "sender": "alice",
                            "content": "hello",
                            "content_hash": "a" * 64,
                            "previous_hash": "0" * 64,
                            "message_hash": "b" * 64,
                        }
                    ],
                },
            )
            return
        if self.path == "/rooms/general/verify":
            self.send_json(
                200,
                {"room": "general", "valid": True, "checked": 1, "head_hash": "b" * 64, "errors": []},
            )
            return
        self.send_json(404, {"detail": "not found"})

    def log_message(self, format, *args):
        return

    def send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture
def fake_relay():
    FakeRelayHandler.requests = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeRelayHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


def test_post_message_sends_expected_payload_and_secret(fake_relay):
    client = MeshRelayClient(fake_relay, post_secret="change-me")

    result = client.post_message("general", "alice", "hello")

    assert result["sequence"] == 1
    assert FakeRelayHandler.requests[0] == {
        "method": "POST",
        "path": "/rooms/general/messages",
        "secret": "change-me",
        "payload": {"sender": "alice", "content": "hello"},
    }


def test_list_messages_adds_query_parameters(fake_relay):
    client = MeshRelayClient(fake_relay)

    result = client.list_messages("general", after=7, limit=25)

    assert result["messages"][0]["content"] == "hello"
    assert FakeRelayHandler.requests[0]["path"] == "/rooms/general/messages?limit=25&after=7"


def test_verify_room_returns_relay_result(fake_relay):
    client = MeshRelayClient(fake_relay)

    result = client.verify_room("general")

    assert result["valid"] is True
    assert result["checked"] == 1


def test_http_errors_raise_mesh_relay_error(fake_relay):
    client = MeshRelayClient(fake_relay)

    with pytest.raises(MeshRelayError, match="HTTP 404"):
        client._request("GET", "/missing")
