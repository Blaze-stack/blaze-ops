from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chainlog_backup_archiver.bundle import read_bundle_manifest, write_snapshot_bundle
from chainlog_backup_archiver.verifier import verify_bundle


class BundleVerifyTests(unittest.TestCase):
    def test_writes_signed_bundle_and_verifies_it(self) -> None:
        events = [
            {"id": "evt-1", "type": "chainlog.event.created", "created_at": "2026-06-18T10:00:00Z"},
            {"id": "evt-2", "type": "chainlog.event.updated", "created_at": "2026-06-18T10:05:00Z"},
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            result = write_snapshot_bundle(
                events=events,
                archive_dir=temp_dir,
                source={"type": "file", "uri": "fixture.jsonl"},
                hmac_secret="test-secret",
                signing_key_id="test-key",
                created_at="2026-06-18T12:00:00Z",
            )

            self.assertTrue(result.bundle_path.exists())
            self.assertTrue(result.bundle_path.name.startswith("chainlog-snapshot-20260618T120000Z-"))
            manifest = read_bundle_manifest(result.bundle_path)
            self.assertEqual(manifest["events"]["count"], 2)
            self.assertEqual(manifest["signing"]["key_id"], "test-key")

            verified = verify_bundle(result.bundle_path, hmac_secret="test-secret", require_signature=True)
            self.assertTrue(verified.ok, verified.issues)
            self.assertTrue(verified.signature_valid)
            self.assertEqual(verified.event_count, 2)

            unchecked = verify_bundle(result.bundle_path)
            self.assertTrue(unchecked.ok, unchecked.issues)
            self.assertIsNone(unchecked.signature_valid)
            self.assertTrue(unchecked.warnings)

            bad_secret = verify_bundle(result.bundle_path, hmac_secret="wrong", require_signature=True)
            self.assertFalse(bad_secret.ok)
            self.assertIn("manifest HMAC signature is invalid", bad_secret.issues)

    def test_unsigned_bundle_can_require_signature(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            result = write_snapshot_bundle(
                events=[{"id": "evt-1"}],
                archive_dir=temp_dir,
                source={"type": "file", "uri": "fixture.jsonl"},
                created_at="2026-06-18T12:00:00Z",
            )
            verified = verify_bundle(result.bundle_path, require_signature=True)
            self.assertFalse(verified.ok)
            self.assertIn("manifest is not signed", verified.issues)


if __name__ == "__main__":
    unittest.main()
