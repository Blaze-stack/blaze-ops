from __future__ import annotations

import csv
import io
import hashlib
import json
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from edgepower_task_pack.errors import TaskExecutionError, ValidationError
from edgepower_task_pack.runner import available_tasks, run_task


class TestSafeHandlers(unittest.TestCase):
    def test_available_tasks(self) -> None:
        self.assertEqual(
            available_tasks(),
            ["checksum", "csv_profile", "http_probe", "json_transform", "sha256", "sleep"],
        )

    def test_sha256(self) -> None:
        result = run_task("sha256", {"text": "edgepower"})["result"]
        self.assertEqual(result["digest"], hashlib.sha256(b"edgepower").hexdigest())
        self.assertEqual(result["bytes"], 9)

    def test_sha256_rejects_extra_fields(self) -> None:
        with self.assertRaises(ValidationError):
            run_task("sha256", {"text": "ok", "command": "whoami"})

    def test_checksum_file_under_base_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            data = base / "payload.txt"
            data.write_text("safe data", encoding="utf-8")

            result = run_task(
                "checksum",
                {"base_dir": str(base), "path": "payload.txt", "algorithm": "sha256"},
            )["result"]

            self.assertEqual(result["digest"], hashlib.sha256(b"safe data").hexdigest())
            self.assertEqual(result["bytes"], 9)

    def test_checksum_rejects_path_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base"
            base.mkdir()
            outside = Path(tmp) / "outside.txt"
            outside.write_text("nope", encoding="utf-8")

            with self.assertRaises(ValidationError):
                run_task("checksum", {"base_dir": str(base), "path": str(outside)})

    def test_checksum_respects_max_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            data = base / "payload.txt"
            data.write_text("too large", encoding="utf-8")

            with self.assertRaises(TaskExecutionError):
                run_task("checksum", {"base_dir": str(base), "path": "payload.txt", "max_bytes": 2})

    def test_json_transform_selects_and_renames_fields(self) -> None:
        result = run_task(
            "json_transform",
            {
                "records": [{"id": 1, "name": "Ada", "secret": "hidden"}, {"id": 2, "name": "Lin"}],
                "fields": ["id", "name"],
                "rename": {"id": "user_id"},
            },
        )["result"]

        self.assertEqual(
            result,
            {"count": 2, "records": [{"user_id": 1, "name": "Ada"}, {"user_id": 2, "name": "Lin"}]},
        )

    def test_json_transform_requires_records_array(self) -> None:
        with self.assertRaises(ValidationError):
            run_task("json_transform", {"records": {"id": 1}, "fields": ["id"]})

    def test_csv_profile_reports_row_column_stats(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            csv_path = base / "data.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["name", "score"])
                writer.writerow(["Ada", "10"])
                writer.writerow(["Lin", ""])
                writer.writerow(["", ""])

            result = run_task("csv_profile", {"base_dir": str(base), "path": "data.csv"})["result"]

            self.assertEqual(result["rows"], 3)
            self.assertEqual(result["columns"], 2)
            self.assertEqual(result["empty_rows"], 1)
            self.assertEqual(result["column_stats"][0]["non_empty"], 2)
            self.assertEqual(result["column_stats"][1]["non_empty"], 1)

    def test_csv_profile_rejects_path_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base"
            base.mkdir()
            outside = Path(tmp) / "outside.csv"
            outside.write_text("a\n1\n", encoding="utf-8")

            with self.assertRaises(ValidationError):
                run_task("csv_profile", {"base_dir": str(base), "path": str(outside)})

    def test_http_probe_gets_metadata_with_body_hash_only(self) -> None:
        with FakeHttpServer(body=b"hello world", content_type="text/plain") as server:
            result = run_task(
                "http_probe",
                {"url": server.url, "timeout_seconds": 2, "max_bytes": 5},
            )["result"]

            self.assertEqual(result["status"], 200)
            self.assertEqual(result["content_type"], "text/plain")
            self.assertEqual(result["sample_bytes"], 5)
            self.assertTrue(result["body_truncated"])
            self.assertEqual(result["body_sha256"], hashlib.sha256(b"hello").hexdigest())
            self.assertNotIn("Authorization", result["headers"])

    def test_http_probe_rejects_credentials_and_non_http(self) -> None:
        with self.assertRaises(ValidationError):
            run_task("http_probe", {"url": "http://user:pass@example.test"})
        with self.assertRaises(ValidationError):
            run_task("http_probe", {"url": "file:///etc/passwd"})

    def test_sleep_is_bounded_by_schema(self) -> None:
        start = time.monotonic()
        result = run_task("sleep", {"seconds": 0.01})["result"]
        self.assertLess(time.monotonic() - start, 1.0)
        self.assertGreaterEqual(result["slept_seconds"], 0.0)

        with self.assertRaises(ValidationError):
            run_task("sleep", {"seconds": 31})

    def test_unknown_task_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            run_task("python_eval", {"code": "1 + 1"})


class FakeHttpServer:
    def __init__(self, body: bytes, content_type: str) -> None:
        self.body = body
        self.content_type = content_type
        self.server: ThreadingHTTPServer | None = None
        self.thread: threading.Thread | None = None
        self.url = ""

    def __enter__(self) -> "FakeHttpServer":
        body = self.body
        content_type = self.content_type

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Authorization", "should-not-leak")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        host, port = self.server.server_address
        self.url = f"http://{host}:{port}/probe"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
        if self.thread is not None:
            self.thread.join(timeout=2)


class TestCli(unittest.TestCase):
    def test_cli_runs_task_from_json(self) -> None:
        from edgepower_task_pack.cli import main

        with tempfile.TemporaryDirectory() as tmp:
            task_file = Path(tmp) / "task.json"
            task_file.write_text(json.dumps({"task": "sha256", "payload": {"text": "cli"}}), encoding="utf-8")
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                self.assertEqual(main([str(task_file)]), 0)
            self.assertIn('"task": "sha256"', stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
