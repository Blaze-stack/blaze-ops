from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chainlog_backup_archiver.cli import main


class CliTests(unittest.TestCase):
    def test_backup_verify_list_and_prune(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "events.jsonl"
            archive = root / "archive"
            completed = root / "completed.jsonl"
            source.write_text('{"id":"evt-1","created_at":"2026-06-18T10:00:00Z"}\n', encoding="utf-8")
            os.environ["CHAINLOG_ARCHIVER_TEST_SECRET"] = "test-secret"

            backup_out = io.StringIO()
            backup_err = io.StringIO()
            backup_code = main(
                [
                    "backup",
                    "--source-file",
                    str(source),
                    "--archive-dir",
                    str(archive),
                    "--hmac-secret-env",
                    "CHAINLOG_ARCHIVER_TEST_SECRET",
                    "--signing-key-id",
                    "test-key",
                    "--publish-jsonl",
                    str(completed),
                    "--json",
                ],
                stdout=backup_out,
                stderr=backup_err,
            )

            self.assertEqual(backup_code, 0, backup_err.getvalue())
            backup_payload = json.loads(backup_out.getvalue())
            bundle_path = backup_payload["bundle_path"]
            self.assertTrue(Path(bundle_path).exists())
            self.assertTrue(completed.exists())

            verify_out = io.StringIO()
            verify_code = main(
                [
                    "verify",
                    bundle_path,
                    "--hmac-secret-env",
                    "CHAINLOG_ARCHIVER_TEST_SECRET",
                    "--require-signature",
                    "--json",
                ],
                stdout=verify_out,
                stderr=io.StringIO(),
            )
            self.assertEqual(verify_code, 0)
            self.assertTrue(json.loads(verify_out.getvalue())[0]["ok"])

            list_out = io.StringIO()
            list_code = main(["list", "--archive-dir", str(archive), "--json"], stdout=list_out, stderr=io.StringIO())
            self.assertEqual(list_code, 0)
            self.assertEqual(len(json.loads(list_out.getvalue())), 1)

            prune_out = io.StringIO()
            prune_code = main(
                ["prune", "--archive-dir", str(archive), "--keep-last", "1", "--dry-run", "--json"],
                stdout=prune_out,
                stderr=io.StringIO(),
            )
            self.assertEqual(prune_code, 0)
            self.assertEqual(json.loads(prune_out.getvalue())["candidates"], [])

    def test_backup_rejects_missing_secret_env_when_signing_configured(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "events.jsonl"
            source.write_text('{"id":"evt-1"}\n', encoding="utf-8")
            stderr = io.StringIO()

            code = main(
                [
                    "backup",
                    "--source-file",
                    str(source),
                    "--archive-dir",
                    str(root / "archive"),
                    "--hmac-secret-env",
                    "CHAINLOG_ARCHIVER_DOES_NOT_EXIST",
                ],
                stdout=io.StringIO(),
                stderr=stderr,
            )

            self.assertEqual(code, 2)
            self.assertIn("environment variable CHAINLOG_ARCHIVER_DOES_NOT_EXIST is not set", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
