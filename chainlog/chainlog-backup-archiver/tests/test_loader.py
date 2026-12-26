from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chainlog_backup_archiver.errors import ArchiverError
from chainlog_backup_archiver.loader import extract_events, load_events_from_file


class LoaderTests(unittest.TestCase):
    def test_extracts_events_from_common_shapes(self) -> None:
        event = {"id": "evt-1", "type": "chainlog.event.created"}
        self.assertEqual(extract_events([event]), [event])
        self.assertEqual(extract_events({"events": [event]}), [event])
        self.assertEqual(extract_events({"data": {"events": [event]}}), [event])
        self.assertEqual(extract_events(event), [event])

    def test_loads_json_and_jsonl_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            json_path = root / "events.json"
            jsonl_path = root / "events.jsonl"
            json_path.write_text(json.dumps({"events": [{"id": "a"}, {"id": "b"}]}), encoding="utf-8")
            jsonl_path.write_text('{"id":"c"}\n\n{"id":"d"}\n', encoding="utf-8")

            self.assertEqual([event["id"] for event in load_events_from_file(json_path)], ["a", "b"])
            self.assertEqual([event["id"] for event in load_events_from_file(jsonl_path)], ["c", "d"])

    def test_rejects_non_object_events(self) -> None:
        with self.assertRaises(ArchiverError):
            extract_events(["not-an-object"])


if __name__ == "__main__":
    unittest.main()
