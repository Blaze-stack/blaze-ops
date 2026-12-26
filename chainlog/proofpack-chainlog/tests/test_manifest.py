import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

from proofpack_chainlog.cli import main
from proofpack_chainlog.manifest import (
    aggregate_root_hash,
    create_manifest,
    publish_manifest_summary,
    sha256_file,
    verify_manifest,
    write_manifest,
)


SECRET = "unit-test-secret"


def test_sha256_file(tmp_path: Path) -> None:
    target = tmp_path / "hello.txt"
    target.write_bytes(b"hello\n")

    assert sha256_file(target) == "5891b5b522d5df086d0ff0b110fbd9d21bb4fc7163af34d08286a2e846f6be03"


def test_manifest_creation_is_deterministic_for_same_files(tmp_path: Path) -> None:
    (tmp_path / "b.txt").write_text("bravo", encoding="utf-8")
    (tmp_path / "a.txt").write_text("alpha", encoding="utf-8")

    manifest = create_manifest([tmp_path], tmp_path, "tester", SECRET)
    files = manifest["files"]

    assert [record["path"] for record in files] == ["a.txt", "b.txt"]
    assert manifest["root_hash"] == aggregate_root_hash(files)
    assert manifest["signer"]["id"] == "tester"
    assert manifest["signer"]["algorithm"] == "HMAC-SHA256"
    assert manifest["signer"]["signature"]


def test_verify_manifest_success(tmp_path: Path) -> None:
    (tmp_path / "sample.txt").write_text("stable", encoding="utf-8")
    manifest_path = tmp_path / "proof.json"
    write_manifest(create_manifest([tmp_path / "sample.txt"], tmp_path, "tester", SECRET), manifest_path)

    result = verify_manifest(manifest_path, tmp_path, SECRET)

    assert result.ok is True
    assert result.signature_ok is True
    assert result.root_hash_ok is True
    assert result.checked_files == 1


def test_verify_detects_file_tampering(tmp_path: Path) -> None:
    target = tmp_path / "sample.txt"
    target.write_text("stable", encoding="utf-8")
    manifest_path = tmp_path / "proof.json"
    write_manifest(create_manifest([target], tmp_path, "tester", SECRET), manifest_path)

    target.write_text("changed", encoding="utf-8")
    result = verify_manifest(manifest_path, tmp_path, SECRET)

    assert result.ok is False
    assert result.changed_files == ["sample.txt"]
    assert result.signature_ok is True


def test_verify_detects_manifest_tampering(tmp_path: Path) -> None:
    target = tmp_path / "sample.txt"
    target.write_text("stable", encoding="utf-8")
    manifest_path = tmp_path / "proof.json"
    manifest = create_manifest([target], tmp_path, "tester", SECRET)
    write_manifest(manifest, manifest_path)

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data["files"][0]["size"] = 999
    manifest_path.write_text(json.dumps(data), encoding="utf-8")
    result = verify_manifest(manifest_path, tmp_path, SECRET)

    assert result.ok is False
    assert result.signature_ok is False
    assert result.changed_files == ["sample.txt"]


def test_cli_create_verify_and_inspect(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("PROOFPACK_HMAC_SECRET", SECRET)
    (tmp_path / "sample.txt").write_text("cli", encoding="utf-8")
    manifest_path = tmp_path / "proof.json"

    assert main(["create", str(tmp_path / "sample.txt"), "--base", str(tmp_path), "--signer-id", "cli", "--output", str(manifest_path)]) == 0
    assert main(["verify", str(manifest_path), "--base", str(tmp_path)]) == 0
    assert main(["inspect", str(manifest_path)]) == 0


class CaptureHandler(BaseHTTPRequestHandler):
    received_path = ""
    received_body = b""

    def do_POST(self):  # noqa: N802
        CaptureHandler.received_path = self.path
        length = int(self.headers["Content-Length"])
        CaptureHandler.received_body = self.rfile.read(length)
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"accepted": true}')

    def log_message(self, format, *args):  # noqa: A002
        return


def test_publish_posts_public_safe_summary(tmp_path: Path) -> None:
    secret_file = tmp_path / "secret.txt"
    secret_file.write_text("do not upload this content", encoding="utf-8")
    manifest_path = tmp_path / "proof.json"
    write_manifest(create_manifest([secret_file], tmp_path, "tester", SECRET), manifest_path)

    server = HTTPServer(("127.0.0.1", 0), CaptureHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        result = publish_manifest_summary(manifest_path, f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
        thread.join(timeout=5)

    body = json.loads(CaptureHandler.received_body.decode("utf-8"))
    assert result["accepted"] is True
    assert CaptureHandler.received_path == "/events"
    assert body["type"] == "proofpack.manifest.v1"
    assert body["file_count"] == 1
    assert "files" not in body
    assert "do not upload this content" not in CaptureHandler.received_body.decode("utf-8")
