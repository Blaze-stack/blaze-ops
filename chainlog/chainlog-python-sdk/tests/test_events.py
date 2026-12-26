import hashlib
import tempfile
import unittest
from pathlib import Path

from chainlog_sdk import ChainlogEvent, file_artifact, hash_file


class EventTests(unittest.TestCase):
    def test_event_payload_trims_required_fields(self):
        event = ChainlogEvent(kind=" deploy ", message=" done ", actor="")
        payload = event.to_payload()
        self.assertEqual("deploy", payload["kind"])
        self.assertEqual("done", payload["message"])
        self.assertEqual("unknown", payload["actor"])

    def test_event_rejects_blank_kind(self):
        with self.assertRaises(ValueError):
            ChainlogEvent(kind=" ", message="x").to_payload()

    def test_file_artifact_hashes_without_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.txt"
            path.write_text("hello", encoding="utf-8")
            artifact = file_artifact(path, base_path=tmp)

        self.assertEqual("manifest.txt", artifact["path"])
        self.assertEqual(5, artifact["bytes"])
        self.assertEqual(hashlib.sha256(b"hello").hexdigest(), artifact["sha256"])

    def test_hash_file_matches_sha256(self):
        with tempfile.NamedTemporaryFile(delete=False) as handle:
            handle.write(b"abc")
            path = handle.name

        try:
            self.assertEqual(hashlib.sha256(b"abc").hexdigest(), hash_file(path))
        finally:
            Path(path).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()

