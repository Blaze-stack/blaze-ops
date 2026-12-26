from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from .crypto import AnchorError, Signer, anchor_hash, signing_payload, verify_signature


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def verify_url(base_url: str) -> str:
    if not base_url:
        raise AnchorError("CHAINLOG_URL or --chainlog-url is required")
    normalized = base_url.rstrip("/")
    if normalized.endswith("/verify"):
        return normalized
    return urljoin(normalized + "/", "verify")


def read_chainlog_verify(chainlog_url: str, timeout: float = 10.0) -> dict[str, Any]:
    url = verify_url(chainlog_url)
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "chainlog-anchor/0.1"})
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read()
    except HTTPError as exc:
        raise AnchorError(f"Chainlog /verify returned HTTP {exc.code}") from exc
    except URLError as exc:
        raise AnchorError(f"Could not reach Chainlog /verify: {exc.reason}") from exc
    try:
        data = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise AnchorError("Chainlog /verify did not return valid JSON") from exc
    return normalize_verify_response(data)


def normalize_verify_response(data: dict[str, Any]) -> dict[str, Any]:
    head_hash = data.get("head_hash")
    event_count = data.get("event_count", data.get("events_count", data.get("count")))
    if not isinstance(head_hash, str) or not head_hash:
        raise AnchorError("Chainlog /verify response must include non-empty head_hash")
    if not isinstance(event_count, int) or event_count < 0:
        raise AnchorError("Chainlog /verify response must include non-negative integer event_count")
    return {"head_hash": head_hash, "event_count": event_count}


def read_previous_anchor_hash(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    last_line = None
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                last_line = line
    if last_line is None:
        return None
    try:
        record = json.loads(last_line)
    except json.JSONDecodeError as exc:
        raise AnchorError(f"Last anchor line is invalid JSON in {path}") from exc
    value = record.get("anchor_hash")
    if not isinstance(value, str) or not value:
        raise AnchorError(f"Last anchor in {path} is missing anchor_hash")
    return value


def build_anchor_record(
    source_url: str,
    verify_data: dict[str, Any],
    signer: Signer,
    previous_hash: Optional[str],
    observed_at: Optional[str] = None,
) -> dict[str, Any]:
    identity = signer.identity
    record: dict[str, Any] = {
        "version": 1,
        "source_url": verify_url(source_url),
        "observed_at": observed_at or utc_now_iso(),
        "event_count": verify_data["event_count"],
        "head_hash": verify_data["head_hash"],
        "previous_anchor_hash": previous_hash,
        "signature_algorithm": identity.algorithm,
        "key_id": identity.key_id,
        "public_key": identity.public_key,
    }
    record["signature"] = signer.sign(signing_payload(record))
    record["anchor_hash"] = anchor_hash(record)
    return record


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")


def post_anchor(post_url: str, record: dict[str, Any], timeout: float = 10.0) -> None:
    body = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
    request = Request(
        post_url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "chainlog-anchor/0.1",
        },
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status >= 400:
                raise AnchorError(f"Anchor POST returned HTTP {response.status}")
    except HTTPError as exc:
        raise AnchorError(f"Anchor POST returned HTTP {exc.code}") from exc
    except URLError as exc:
        raise AnchorError(f"Could not POST anchor: {exc.reason}") from exc


def anchor_once(
    chainlog_url: str,
    output_path: Path,
    signer: Signer,
    post_url: Optional[str] = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    verify_data = read_chainlog_verify(chainlog_url, timeout=timeout)
    previous_hash = read_previous_anchor_hash(output_path)
    record = build_anchor_record(chainlog_url, verify_data, signer, previous_hash)
    append_jsonl(output_path, record)
    if post_url:
        post_anchor(post_url, record, timeout=timeout)
    return record


def anchor_loop(
    chainlog_url: str,
    output_path: Path,
    signer: Signer,
    interval: float,
    post_url: Optional[str] = None,
    timeout: float = 10.0,
) -> None:
    if interval <= 0:
        raise AnchorError("Interval must be greater than zero")
    while True:
        anchor_once(chainlog_url, output_path, signer, post_url=post_url, timeout=timeout)
        time.sleep(interval)


def verify_local(path: Path, hmac_secret: Optional[bytes] = None) -> int:
    if not path.exists():
        raise AnchorError(f"Anchor file not found: {path}")
    previous_hash = None
    count = 0
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise AnchorError(f"Line {line_number}: invalid JSON") from exc
            if record.get("previous_anchor_hash") != previous_hash:
                raise AnchorError(f"Line {line_number}: previous_anchor_hash does not match prior anchor")
            expected_hash = anchor_hash(record)
            if record.get("anchor_hash") != expected_hash:
                raise AnchorError(f"Line {line_number}: anchor_hash mismatch")
            try:
                verify_signature(record, hmac_secret=hmac_secret)
            except AnchorError as exc:
                raise AnchorError(f"Line {line_number}: {exc}") from exc
            previous_hash = expected_hash
            count += 1
    return count
