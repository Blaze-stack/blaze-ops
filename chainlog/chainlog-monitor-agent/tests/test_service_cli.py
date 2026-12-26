from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr

from chainlog_monitor_agent.cli import main
from chainlog_monitor_agent.models import AppConfig, MonitorResult, OutputConfig, Settings
from chainlog_monitor_agent.outputs import Output
from chainlog_monitor_agent.service import MonitorService


class CollectingOutput(Output):
    def __init__(self):
        super().__init__(OutputConfig(type="console", send="all"))
        self.events = []

    def send(self, results):
        self.events.extend(self.selected_events(results))


class ServiceCliTests(unittest.TestCase):
    def test_service_writes_history_and_outputs_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = AppConfig(
                settings=Settings(history_file=tmp + "/history.jsonl"),
                monitors=[],
                outputs=[],
            )
            output = CollectingOutput()
            service = MonitorService(config, outputs=[output])
            result = MonitorResult(
                monitor="web",
                probe="http",
                target="https://example.com",
                checked_at="2026-06-18T12:00:00Z",
                status="up",
                severity="info",
                ok=True,
                message="Monitor web is up",
            )
            service.history.append_many([result])
            output.send([result])
            self.assertEqual(output.events[0]["monitor"], "web")
            with open(config.settings.history_file, "r", encoding="utf-8") as handle:
                self.assertIn('"monitor":"web"', handle.read())

    def test_cli_reports_missing_config(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = main(["--config", "does-not-exist.json", "--validate-config"])
        self.assertEqual(code, 2)
        self.assertIn("config error", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
