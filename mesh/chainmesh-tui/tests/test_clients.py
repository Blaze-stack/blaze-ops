from __future__ import annotations

import json
import os
import unittest

from chainmesh_tui.clients import ChainlogClient, HttpRequest, MeshRelayClient, build_url, format_endpoint
from chainmesh_tui.config import ServiceConfig


class ClientTests(unittest.TestCase):
    def test_build_url_encodes_query(self) -> None:
        url = build_url("http://example.test/api/", "/events", {"limit": 10, "search": "hello world"})
        self.assertEqual(url, "http://example.test/api/events?limit=10&search=hello+world")

    def test_format_endpoint_quotes_room(self) -> None:
        self.assertEqual(format_endpoint("/rooms/{room}/messages", room="ops room"), "/rooms/ops%20room/messages")

    def test_chainlog_events_builds_request(self) -> None:
        captured: list[HttpRequest] = []

        def transport(request: HttpRequest, timeout: float) -> bytes:
            captured.append(request)
            self.assertEqual(timeout, 3.0)
            return json.dumps({"events": [{"id": "e1"}]}).encode("utf-8")

        service = ServiceConfig(
            base_url="http://chainlog.test",
            endpoints={"events": "/api/events"},
            timeout_seconds=3.0,
        )
        records = ChainlogClient(service, transport=transport).events(limit=5, since="2026-01-01T00:00:00Z")

        self.assertEqual(records, [{"id": "e1"}])
        self.assertEqual(captured[0].method, "GET")
        self.assertEqual(captured[0].url, "http://chainlog.test/api/events?limit=5&since=2026-01-01T00%3A00%3A00Z")
        self.assertIsNone(captured[0].body)

    def test_mesh_post_builds_payload_and_auth_header(self) -> None:
        captured: list[HttpRequest] = []
        os.environ["MESH_TEST_TOKEN"] = "secret-token"
        self.addCleanup(lambda: os.environ.pop("MESH_TEST_TOKEN", None))

        def transport(request: HttpRequest, timeout: float) -> str:
            captured.append(request)
            return '{"ok": true}'

        service = ServiceConfig(
            base_url="http://mesh.test",
            endpoints={"post_message": "/rooms/{room}/messages"},
            token_env="MESH_TEST_TOKEN",
        )
        response = MeshRelayClient(service, transport=transport).post_message(
            "ops",
            "hello",
            author="edie",
            metadata={"kind": "test"},
        )

        self.assertEqual(response, {"ok": True})
        self.assertEqual(captured[0].method, "POST")
        self.assertEqual(captured[0].url, "http://mesh.test/rooms/ops/messages")
        self.assertEqual(captured[0].headers["Authorization"], "Bearer secret-token")
        self.assertEqual(
            json.loads(captured[0].body.decode("utf-8")),
            {"author": "edie", "metadata": {"kind": "test"}, "text": "hello"},
        )


if __name__ == "__main__":
    unittest.main()
