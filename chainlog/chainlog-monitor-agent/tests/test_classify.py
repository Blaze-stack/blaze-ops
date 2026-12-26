from __future__ import annotations

import unittest

from chainlog_monitor_agent.classify import classify_result
from chainlog_monitor_agent.models import HttpMonitor, ProbeObservation, TcpMonitor


class ClassificationTests(unittest.TestCase):
    def test_http_up_when_status_content_and_latency_pass(self):
        monitor = HttpMonitor(name="web", url="https://example.com", expected_statuses=[200], expect_text="ok")
        observation = ProbeObservation(
            monitor_name="web",
            probe="http",
            target=monitor.safe_target,
            checked_at="2026-06-18T12:00:00Z",
            latency_ms=50,
            status_code=200,
            body_text="ok",
        )
        result = classify_result(monitor, observation)
        self.assertTrue(result.ok)
        self.assertEqual(result.status, "up")
        self.assertEqual(result.severity, "info")

    def test_http_bad_status_is_degraded_not_down(self):
        monitor = HttpMonitor(name="web", url="https://example.com", expected_statuses=[200])
        observation = ProbeObservation(
            monitor_name="web",
            probe="http",
            target=monitor.safe_target,
            checked_at="2026-06-18T12:00:00Z",
            latency_ms=50,
            status_code=500,
        )
        result = classify_result(monitor, observation)
        self.assertFalse(result.ok)
        self.assertEqual(result.status, "degraded")
        self.assertIn("HTTP status 500", result.message)

    def test_content_failure_is_degraded(self):
        monitor = HttpMonitor(name="web", url="https://example.com", expected_statuses=[200], reject_text="maintenance")
        observation = ProbeObservation(
            monitor_name="web",
            probe="http",
            target=monitor.safe_target,
            checked_at="2026-06-18T12:00:00Z",
            latency_ms=50,
            status_code=200,
            body_text="maintenance",
        )
        result = classify_result(monitor, observation)
        self.assertEqual(result.status, "degraded")
        self.assertFalse(result.content_ok)

    def test_network_error_is_down(self):
        monitor = TcpMonitor(name="port", host="example.com", port=443)
        observation = ProbeObservation(
            monitor_name="port",
            probe="tcp",
            target=monitor.safe_target,
            checked_at="2026-06-18T12:00:00Z",
            latency_ms=10,
            error_type="ConnectionRefusedError",
        )
        result = classify_result(monitor, observation)
        self.assertEqual(result.status, "down")
        self.assertEqual(result.severity, "error")

    def test_latency_threshold_degrades_successful_probe(self):
        monitor = TcpMonitor(name="port", host="example.com", port=443, latency_warn_ms=5)
        observation = ProbeObservation(
            monitor_name="port",
            probe="tcp",
            target=monitor.safe_target,
            checked_at="2026-06-18T12:00:00Z",
            latency_ms=10,
        )
        result = classify_result(monitor, observation)
        self.assertEqual(result.status, "degraded")
        self.assertIn("latency", result.message)


if __name__ == "__main__":
    unittest.main()
