from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chainlog_backup_archiver.outputs import build_backup_completed_event, write_event_jsonl


class OutputTests(unittest.TestCase):
    def test_builds_backup_completed_payload_without_secrets(self) -> None:
        manifest = {
            "events": {"count": 2, "content_sha256": "events-hash"},
            "source": {"type": "file", "uri": "events.jsonl"},
            "signing": {"algorithm": "hmac-sha256", "key_id": "key-id", "signature": "signature"},
        }
        event = build_backup_completed_event(
            manifest=manifest,
            bundle_path="archives/bundle.tar.gz",
            bundle_sha256="bundle-hash",
        )

        self.assertEqual(event["type"], "backup.completed")
        self.assertEqual(event["data"]["event_count"], 2)
        self.assertTrue(event["data"]["signed"])
        self.assertNotIn("secret", json.dumps(event).lower())

    def test_writes_output_jsonl(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "completed.jsonl"
            write_event_jsonl(output_path, {"id": "backup-1", "type": "backup.completed"})

            lines = output_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            self.assertEqual(json.loads(lines[0])["type"], "backup.completed")


if __name__ == "__main__":
    unittest.main()
