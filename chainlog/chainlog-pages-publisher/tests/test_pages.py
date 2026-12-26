from __future__ import annotations

import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from chainlog_pages_publisher.client import fetch_events, normalize_events
from chainlog_pages_publisher.cli import main
from chainlog_pages_publisher.publisher import publish_site, render_html


class PagesPublisherTests(unittest.TestCase):
    def test_normalize_events_accepts_common_envelopes(self) -> None:
        self.assertEqual(normalize_events({"events": [{"sequence": 1}]}), [{"sequence": 1}])
        self.assertEqual(normalize_events([{"sequence": 2}]), [{"sequence": 2}])
        self.assertEqual(normalize_events({"events": ["bad", {"sequence": 3}]}), [{"sequence": 3}])

    def test_render_html_escapes_event_content(self) -> None:
        html = render_html(
            [{"message": "<script>alert(1)</script>", "hash": "abc"}],
            title="Title",
            description="Desc",
            source_url="http://example.test",
            generated_at="2026-06-18T00:00:00Z",
        )

        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>alert", html)

    def test_publish_site_writes_expected_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = publish_site(
                [{"sequence": 1, "message": "hello", "hash": "hash-1"}],
                Path(tmp),
                title="Test Log",
                description="Recent events",
                source_url="http://chainlog.test",
            )
            manifest = json.loads((Path(tmp) / "manifest.json").read_text(encoding="utf-8"))

        self.assertEqual(result["event_count"], 1)
        self.assertEqual(manifest["head_hash"], "hash-1")

    def test_fetch_and_cli_with_fake_server(self) -> None:
        server = FakeChainlogServer()
        try:
            events = fetch_events(server.url, limit=5)
            with tempfile.TemporaryDirectory() as tmp:
                exit_code = main(["--chainlog-url", server.url, "--output", tmp, "--limit", "5"])
                content = (Path(tmp) / "events.jsonl").read_text(encoding="utf-8")
        finally:
            server.close()

        self.assertEqual(events[0]["message"], "ready")
        self.assertEqual(exit_code, 0)
        self.assertIn('"message": "ready"', content)


class FakeChainlogServer:
    def __init__(self) -> None:
        self.httpd = HTTPServer(("127.0.0.1", 0), FakeHandler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.httpd.server_address
        self.url = f"http://{host}:{port}"

    def close(self) -> None:
        self.httpd.shutdown()
        self.thread.join(timeout=5)
        self.httpd.server_close()


class FakeHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        payload = {"events": [{"sequence": 1, "message": "ready", "hash": "abc"}]}
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: object) -> None:
        return


if __name__ == "__main__":
    unittest.main()
