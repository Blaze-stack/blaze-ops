import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from public_status_widgets.loaders import JsonLoadError, load_events, load_status

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class LoaderTests(unittest.TestCase):
    def test_load_status_normalizes_aliases_and_numbers(self):
        with tempfile.TemporaryDirectory(dir=PROJECT_ROOT) as temp_dir:
            path = Path(temp_dir) / "status.json"
            path.write_text(
                json.dumps(
                    {
                        "page": {"name": "Ops"},
                        "updated_at": "2026-06-18T12:00:00Z",
                        "services": [
                            {
                                "name": "API",
                                "status": "degraded performance",
                                "uptime": "99.9",
                                "latency_ms": "123",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            status = load_status(path)

        self.assertEqual(status["services"][0]["status"], "degraded")
        self.assertEqual(status["services"][0]["uptime"], 99.9)
        self.assertEqual(status["services"][0]["latency_ms"], 123)

    def test_load_status_rejects_missing_service_name(self):
        with tempfile.TemporaryDirectory(dir=PROJECT_ROOT) as temp_dir:
            path = Path(temp_dir) / "status.json"
            path.write_text(
                json.dumps({"services": [{"status": "ok"}]}),
                encoding="utf-8",
            )
            with self.assertRaises(JsonLoadError):
                load_status(path)

    def test_load_events_accepts_root_array(self):
        with tempfile.TemporaryDirectory(dir=PROJECT_ROOT) as temp_dir:
            path = Path(temp_dir) / "events.json"
            path.write_text(
                json.dumps([{"title": "Deploy maintenance", "status": "resolved"}]),
                encoding="utf-8",
            )
            events = load_events(path)

        self.assertEqual(events[0]["id"], "event-1")
        self.assertEqual(events[0]["type"], "incident")

    def test_load_events_rejects_missing_title(self):
        with tempfile.TemporaryDirectory(dir=PROJECT_ROOT) as temp_dir:
            path = Path(temp_dir) / "events.json"
            path.write_text(json.dumps({"events": [{"status": "open"}]}), encoding="utf-8")
            with self.assertRaises(JsonLoadError):
                load_events(path)


if __name__ == "__main__":
    unittest.main()
