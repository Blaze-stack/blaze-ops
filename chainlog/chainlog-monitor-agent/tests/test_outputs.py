from __future__ import annotations

import io
import json
import unittest

from chainlog_monitor_agent.models import MonitorResult, OutputConfig
from chainlog_monitor_agent.outputs import ConsoleOutput, build_chainlog_payload, build_discord_payload


class OutputTests(unittest.TestCase):
    def test_event_payload_is_public_safe(self):
        result = MonitorResult(
            monitor="web",
            probe="http",
            target="https://example.com/health",
            checked_at="2026-06-18T12:00:00Z",
            status="degraded",
            severity="warning",
            ok=False,
            message="Monitor web is degraded: HTTP status 500 not in [200]",
            latency_ms=12.3,
            status_code=500,
            expected_statuses=[200],
            content_ok=True,
        )
        payload = build_chainlog_payload(result.to_event())
        serialized = json.dumps(payload)
        self.assertEqual(payload["kind"], "monitor.check")
        self.assertEqual(payload["target"], "https://example.com/health")
        self.assertNotIn("Authorization", serialized)
        self.assertNotIn("secret=", serialized)
        self.assertNotIn("response body", serialized)

    def test_discord_payload_disables_mentions(self):
        result = MonitorResult(
            monitor="@everyone",
            probe="tcp",
            target="example.com:443",
            checked_at="2026-06-18T12:00:00Z",
            status="down",
            severity="error",
            ok=False,
            message="Monitor @everyone is down: TimeoutError",
            error_type="TimeoutError",
        )
        payload = build_discord_payload(result.to_event())
        self.assertEqual(payload["allowed_mentions"], {"parse": []})
        self.assertIn("@everyone", payload["content"])

    def test_console_output_filters_failures(self):
        up = MonitorResult(
            monitor="up",
            probe="tcp",
            target="example.com:443",
            checked_at="2026-06-18T12:00:00Z",
            status="up",
            severity="info",
            ok=True,
            message="Monitor up is up",
        )
        down = MonitorResult(
            monitor="down",
            probe="tcp",
            target="example.com:443",
            checked_at="2026-06-18T12:00:00Z",
            status="down",
            severity="error",
            ok=False,
            message="Monitor down is down: TimeoutError",
        )
        stream = io.StringIO()
        output = ConsoleOutput(OutputConfig(type="console", send="failures"), stream=stream)
        output.send([up, down])
        lines = stream.getvalue().strip().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["monitor"], "down")


if __name__ == "__main__":
    unittest.main()
