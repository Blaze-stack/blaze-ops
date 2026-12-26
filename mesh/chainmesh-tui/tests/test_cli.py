from __future__ import annotations

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from chainmesh_tui.cli import build_parser, main


class CliTests(unittest.TestCase):
    def test_parses_events_command(self) -> None:
        args = build_parser().parse_args(["--config", "c.json", "events", "--limit", "10", "--search", "deploy"])

        self.assertEqual(args.command, "events")
        self.assertEqual(args.limit, 10)
        self.assertEqual(args.search, "deploy")

    def test_parses_post_dry_run(self) -> None:
        args = build_parser().parse_args(["post", "ops", "hello", "--dry-run"])

        self.assertEqual(args.command, "post")
        self.assertEqual(args.room, "ops")
        self.assertTrue(args.dry_run)

    def test_verify_file_without_config(self) -> None:
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            path = Path(directory) / "records.json"
            path.write_text(
                "\ufeff" + json.dumps([{"hash": "a"}, {"prev": "a", "hash": "b"}]),
                encoding="utf-8",
            )

            stdout = StringIO()
            with redirect_stdout(stdout):
                exit_code = main(["--json", "verify", "--file", str(path)])

        self.assertEqual(exit_code, 0)
        self.assertIn('"ok": true', stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
