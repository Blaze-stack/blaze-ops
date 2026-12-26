import json
import unittest
from unittest.mock import patch

from chainlog_sdk import ChainlogClient, ChainlogEvent, normalize_event_list


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class ClientTests(unittest.TestCase):
    def test_append_posts_event_with_auth_header(self):
        captured = {}

        def fake_urlopen(request, timeout):
            captured["url"] = request.full_url
            captured["method"] = request.get_method()
            captured["headers"] = dict(request.header_items())
            captured["body"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return FakeResponse({"ok": True})

        client = ChainlogClient("https://chainlog.example.com/", token="secret", timeout=3)
        with patch("urllib.request.urlopen", fake_urlopen):
            result = client.append(ChainlogEvent(kind="test.event", message="hello"))

        self.assertEqual({"ok": True}, result)
        self.assertEqual("https://chainlog.example.com/events", captured["url"])
        self.assertEqual("POST", captured["method"])
        self.assertEqual("Bearer secret", captured["headers"]["Authorization"])
        self.assertEqual("test.event", captured["body"]["kind"])
        self.assertEqual(3, captured["timeout"])

    def test_events_normalizes_wrapped_payload(self):
        def fake_urlopen(request, timeout):
            self.assertEqual("https://chainlog.example.com/events?limit=2&kind=deploy", request.full_url)
            return FakeResponse({"events": [{"kind": "deploy"}, {"kind": "deploy"}]})

        client = ChainlogClient("https://chainlog.example.com")
        with patch("urllib.request.urlopen", fake_urlopen):
            events = client.events(limit=2, kind="deploy")

        self.assertEqual(2, len(events))

    def test_normalize_event_list_accepts_common_shapes(self):
        self.assertEqual([{"a": 1}], normalize_event_list([{"a": 1}, "skip"]))
        self.assertEqual([{"a": 1}], normalize_event_list({"items": [{"a": 1}]}))
        self.assertEqual([{"kind": "x", "message": "y"}], normalize_event_list({"kind": "x", "message": "y"}))
        self.assertEqual([], normalize_event_list({"unexpected": []}))


if __name__ == "__main__":
    unittest.main()

