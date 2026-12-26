from __future__ import annotations

import http.server
import socketserver
import threading
import unittest
from urllib.parse import urlsplit

from chainlog_monitor_agent.models import HttpMonitor, TcpMonitor
from chainlog_monitor_agent.probes import run_probe


class FakeHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/ok":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"service ok")
            return
        if path == "/wrong":
            self.send_response(503)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"maintenance")
            return
        self.send_response(404)
        self.end_headers()

    def do_HEAD(self):
        self.send_response(204)
        self.end_headers()

    def log_message(self, fmt, *args):
        return


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http_server = socketserver.TCPServer(("127.0.0.1", 0), FakeHandler)
        cls.http_thread = threading.Thread(target=cls.http_server.serve_forever, daemon=True)
        cls.http_thread.start()
        cls.http_base = "http://127.0.0.1:%s" % cls.http_server.server_address[1]

        cls.tcp_server = socketserver.TCPServer(("127.0.0.1", 0), socketserver.BaseRequestHandler)
        cls.tcp_thread = threading.Thread(target=cls.tcp_server.serve_forever, daemon=True)
        cls.tcp_thread.start()
        cls.tcp_port = cls.tcp_server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.http_server.shutdown()
        cls.http_server.server_close()
        cls.tcp_server.shutdown()
        cls.tcp_server.server_close()

    def test_http_probe_success_with_content(self):
        monitor = HttpMonitor(
            name="local-web",
            url=self.http_base + "/ok?token=secret",
            expected_statuses=[200],
            expect_text="ok",
        )
        result = run_probe(monitor)
        self.assertEqual(result.status, "up")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.target, self.http_base + "/ok")
        self.assertTrue(result.content_ok)

    def test_http_probe_status_mismatch_is_degraded(self):
        monitor = HttpMonitor(name="local-web", url=self.http_base + "/wrong", expected_statuses=[200])
        result = run_probe(monitor)
        self.assertEqual(result.status, "degraded")
        self.assertEqual(result.status_code, 503)
        self.assertIn("HTTP status", result.message)

    def test_http_head_probe_success(self):
        monitor = HttpMonitor(name="local-head", url=self.http_base + "/anything", method="HEAD", expected_statuses=[204])
        result = run_probe(monitor)
        self.assertEqual(result.status, "up")
        self.assertEqual(result.status_code, 204)

    def test_tcp_probe_success(self):
        monitor = TcpMonitor(name="local-tcp", host="127.0.0.1", port=self.tcp_port)
        result = run_probe(monitor)
        self.assertEqual(result.status, "up")
        self.assertTrue(result.ok)

    def test_tcp_probe_connection_error_is_down(self):
        temp = socketserver.TCPServer(("127.0.0.1", 0), socketserver.BaseRequestHandler)
        closed_port = temp.server_address[1]
        temp.server_close()
        monitor = TcpMonitor(name="closed-tcp", host="127.0.0.1", port=closed_port, timeout_seconds=0.2)
        result = run_probe(monitor)
        self.assertEqual(result.status, "down")
        self.assertFalse(result.ok)
        self.assertIsNotNone(result.error_type)


if __name__ == "__main__":
    unittest.main()
