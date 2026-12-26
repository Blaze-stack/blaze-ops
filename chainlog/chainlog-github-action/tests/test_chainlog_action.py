import hashlib
import importlib.util
import json
from pathlib import Path
from unittest import mock

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "chainlog_action.py"
SPEC = importlib.util.spec_from_file_location("chainlog_action", MODULE_PATH)
chainlog_action = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(chainlog_action)


def test_parse_metadata_accepts_object():
    assert chainlog_action.parse_metadata('{"env":"prod","ok":true}') == {
        "env": "prod",
        "ok": True,
    }


def test_parse_metadata_rejects_non_object():
    with pytest.raises(ValueError, match="JSON object"):
        chainlog_action.parse_metadata('["not", "an", "object"]')


def test_hash_files_expands_globs_and_hashes_contents(tmp_path):
    first = tmp_path / "dist" / "app.txt"
    second = tmp_path / "dist" / "nested" / "asset.txt"
    first.parent.mkdir()
    second.parent.mkdir()
    first.write_text("hello", encoding="utf-8")
    second.write_text("world", encoding="utf-8")

    artifacts, unmatched = chainlog_action.hash_files("dist/**/*.txt", tmp_path)

    assert unmatched == []
    assert artifacts == [
        {
            "path": "dist/app.txt",
            "sha256": hashlib.sha256(b"hello").hexdigest(),
            "bytes": 5,
        },
        {
            "path": "dist/nested/asset.txt",
            "sha256": hashlib.sha256(b"world").hexdigest(),
            "bytes": 5,
        },
    ]


def test_hash_files_tracks_unmatched_specs(tmp_path):
    artifacts, unmatched = chainlog_action.hash_files("missing.zip", tmp_path)

    assert artifacts == []
    assert unmatched == ["missing.zip"]


def test_build_event_includes_public_github_context():
    event = chainlog_action.build_event(
        kind="deploy",
        message="Deployed api",
        actor="octocat",
        metadata={"environment": "production"},
        artifacts=[{"path": "dist/app.zip", "sha256": "abc", "bytes": 3}],
        unmatched_files=[],
        env={
            "GITHUB_REPOSITORY": "org/repo",
            "GITHUB_RUN_ID": "123",
            "GITHUB_SHA": "deadbeef",
            "GITHUB_TOKEN": "secret-token",
        },
    )

    assert event["kind"] == "deploy"
    assert event["metadata"] == {"environment": "production"}
    assert event["artifacts"][0]["path"] == "dist/app.zip"
    assert event["github"] == {
        "repository": "org/repo",
        "run_id": "123",
        "sha": "deadbeef",
    }
    assert "GITHUB_TOKEN" not in json.dumps(event)
    assert "secret-token" not in json.dumps(event)


def test_post_event_sends_json_and_bearer_without_printing_token():
    captured = {}

    class FakeResponse:
        status = 202

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self, _size):
            return b'{"ok":true}'

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["headers"] = dict(request.header_items())
        captured["body"] = request.data
        return FakeResponse()

    with mock.patch.object(chainlog_action.urllib.request, "urlopen", fake_urlopen):
        status, body = chainlog_action.post_event(
            "https://chainlog.example.test/base",
            {"kind": "workflow", "message": "ok"},
            token="super-secret",
        )

    assert status == 202
    assert body == '{"ok":true}'
    assert captured["url"] == "https://chainlog.example.test/base/events"
    assert captured["timeout"] == 30
    assert captured["headers"]["Authorization"] == "Bearer super-secret"
    assert json.loads(captured["body"].decode("utf-8")) == {
        "kind": "workflow",
        "message": "ok",
    }
