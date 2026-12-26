from __future__ import annotations

import json
from pathlib import Path

import pytest

from chainlog_anchor.core import build_anchor_record, verify_local
from chainlog_anchor.crypto import AnchorError, HmacSigner, generate_ed25519_key, load_signer_from_key_file


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_hmac_anchor_chain_verifies(tmp_path: Path) -> None:
    signer = HmacSigner(b"test-secret", "test-hmac")
    output = tmp_path / "anchors.jsonl"

    first = build_anchor_record(
        "http://chainlog.test",
        {"head_hash": "head-one", "event_count": 1},
        signer,
        previous_hash=None,
        observed_at="2026-06-18T00:00:00Z",
    )
    second = build_anchor_record(
        "http://chainlog.test",
        {"head_hash": "head-two", "event_count": 2},
        signer,
        previous_hash=first["anchor_hash"],
        observed_at="2026-06-18T00:01:00Z",
    )
    output.write_text(json.dumps(first) + "\n" + json.dumps(second) + "\n", encoding="utf-8")

    assert verify_local(output, hmac_secret=b"test-secret") == 2


def test_verify_local_rejects_tampered_head_hash(tmp_path: Path) -> None:
    signer = HmacSigner(b"test-secret", "test-hmac")
    output = tmp_path / "anchors.jsonl"
    record = build_anchor_record(
        "http://chainlog.test",
        {"head_hash": "head-one", "event_count": 1},
        signer,
        previous_hash=None,
        observed_at="2026-06-18T00:00:00Z",
    )
    record["head_hash"] = "tampered"
    output.write_text(json.dumps(record) + "\n", encoding="utf-8")

    with pytest.raises(AnchorError, match="anchor_hash mismatch"):
        verify_local(output, hmac_secret=b"test-secret")


def test_verify_local_rejects_broken_chain(tmp_path: Path) -> None:
    signer = HmacSigner(b"test-secret", "test-hmac")
    output = tmp_path / "anchors.jsonl"
    first = build_anchor_record(
        "http://chainlog.test",
        {"head_hash": "head-one", "event_count": 1},
        signer,
        previous_hash=None,
        observed_at="2026-06-18T00:00:00Z",
    )
    second = build_anchor_record(
        "http://chainlog.test",
        {"head_hash": "head-two", "event_count": 2},
        signer,
        previous_hash="wrong",
        observed_at="2026-06-18T00:01:00Z",
    )
    output.write_text(json.dumps(first) + "\n" + json.dumps(second) + "\n", encoding="utf-8")

    with pytest.raises(AnchorError, match="previous_anchor_hash"):
        verify_local(output, hmac_secret=b"test-secret")


def test_ed25519_key_generation_and_verification(tmp_path: Path) -> None:
    key_path = tmp_path / "anchor.ed25519.json"
    generate_ed25519_key(key_path, "ed-test")
    signer = load_signer_from_key_file(key_path)
    output = tmp_path / "anchors.jsonl"
    record = build_anchor_record(
        "http://chainlog.test",
        {"head_hash": "head-one", "event_count": 1},
        signer,
        previous_hash=None,
        observed_at="2026-06-18T00:00:00Z",
    )
    output.write_text(json.dumps(record) + "\n", encoding="utf-8")

    assert verify_local(output) == 1
    [stored] = read_jsonl(output)
    assert stored["signature_algorithm"] == "ed25519"
    assert stored["public_key"]
    assert "private_key" not in stored
