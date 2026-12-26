import json
import unittest
from unittest.mock import patch

from chainlog_sdk import cli


class CliTests(unittest.TestCase):
    def test_append_uses_client(self):
        calls = {}

        class FakeClient:
            def __init__(self, url, token=None, timeout=10.0):
                calls["init"] = (url, token, timeout)

            def append(self, event):
                calls["event"] = event.to_payload()
                return {"ok": True}

        with patch("chainlog_sdk.cli.ChainlogClient", FakeClient), patch("builtins.print") as printed:
            status = cli.main(
                [
                    "--url",
                    "https://chainlog.example.com",
                    "--token",
                    "secret",
                    "append",
                    "--kind",
                    "demo",
                    "--message",
                    "hello",
                    "--metadata-json",
                    '{"env":"test"}',
                ]
            )

        self.assertEqual(0, status)
        self.assertEqual(("https://chainlog.example.com", "secret", 10.0), calls["init"])
        self.assertEqual({"env": "test"}, calls["event"]["metadata"])
        self.assertIn('"ok": true', printed.call_args.args[0])

    def test_events_renders_json(self):
        class FakeClient:
            def __init__(self, *args, **kwargs):
                pass

            def events(self, limit=None, kind=None):
                return [{"kind": kind or "demo", "message": "hello"}]

        with patch("chainlog_sdk.cli.ChainlogClient", FakeClient), patch("builtins.print") as printed:
            status = cli.main(["--url", "https://chainlog.example.com", "events", "--kind", "demo", "--json"])

        self.assertEqual(0, status)
        payload = json.loads(printed.call_args.args[0])
        self.assertEqual("demo", payload["events"][0]["kind"])


if __name__ == "__main__":
    unittest.main()

