from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chainlog_backup_archiver.retention import list_snapshot_bundles, prune_bundles


class RetentionTests(unittest.TestCase):
    def _bundle(self, root: Path, name: str, mtime: datetime) -> Path:
        path = root / name
        path.write_text("placeholder", encoding="utf-8")
        timestamp = mtime.timestamp()
        os.utime(path, (timestamp, timestamp))
        return path

    def test_prunes_oldest_bundles_but_leaves_other_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            old = self._bundle(root, "chainlog-snapshot-20260615T000000Z-aaaaaaaaaaaa.tar.gz", datetime(2026, 6, 15, tzinfo=timezone.utc))
            middle = self._bundle(root, "chainlog-snapshot-20260616T000000Z-bbbbbbbbbbbb.tar.gz", datetime(2026, 6, 16, tzinfo=timezone.utc))
            new = self._bundle(root, "chainlog-snapshot-20260617T000000Z-cccccccccccc.tar.gz", datetime(2026, 6, 17, tzinfo=timezone.utc))
            note = root / "do-not-delete.txt"
            note.write_text("keep", encoding="utf-8")

            result = prune_bundles(root, keep_last=2)

            self.assertEqual(result.deleted, [old])
            self.assertFalse(old.exists())
            self.assertTrue(middle.exists())
            self.assertTrue(new.exists())
            self.assertTrue(note.exists())

    def test_dry_run_reports_candidates_without_deleting(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            old = self._bundle(root, "chainlog-snapshot-20260601T000000Z-aaaaaaaaaaaa.tar.gz", datetime(2026, 6, 1, tzinfo=timezone.utc))
            now = datetime(2026, 6, 18, tzinfo=timezone.utc)

            result = prune_bundles(root, max_age_days=7, dry_run=True, now=now)

            self.assertEqual(result.candidates, [old])
            self.assertEqual(result.deleted, [])
            self.assertTrue(old.exists())
            self.assertEqual(len(list_snapshot_bundles(root)), 1)


if __name__ == "__main__":
    unittest.main()
