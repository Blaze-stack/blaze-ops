import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from machine_fleet_agent.publisher import events_url, post_event, write_json


class PublisherTests(unittest.TestCase):
    def test_events_url_appends_events_once(self):
        self.assertEqual(events_url("https://example.com/"), "https://example.com/events")

    def test_write_json_creates_file(self):
        event = {"kind": "machine.health", "metadata": {"safe": True}}
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "health.json"
            write_json(target, event)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), event)

    @patch("machine_fleet_agent.publisher.request.urlopen")
    def test_post_event_uses_public_events_endpoint(self, urlopen):
        response = Mock()
        response.status = 202
        response.read.return_value = b'{"ok":true}'
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=None)
        urlopen.return_value = response

        result = post_event("https://example.com", {"kind": "machine.health"}, timeout=1)

        self.assertTrue(result["ok"])
        req = urlopen.call_args.args[0]
        self.assertEqual(req.full_url, "https://example.com/events")
        self.assertEqual(req.get_method(), "POST")


if __name__ == "__main__":
    unittest.main()
