"""Canonical hashing and optional HMAC signing helpers."""

from __future__ import annotations

import copy
import hashlib
import hmac
import json
from typing import Any, Mapping


HMAC_SHA256 = "hmac-sha256"


def canonical_json_bytes(value: Any) -> bytes:
    """Return stable JSON bytes suitable for hashing or signing."""

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    """Return the SHA-256 hex digest for raw bytes."""

    return hashlib.sha256(data).hexdigest()


def hmac_sha256_hex(secret: str, payload: bytes) -> str:
    """Return a hex HMAC-SHA256 signature."""

    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def signing_payload(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Build the canonical manifest payload covered by the HMAC signature."""

    payload = copy.deepcopy(dict(manifest))
    signing = dict(payload.get("signing") or {})
    signing.pop("signature", None)
    if signing:
        payload["signing"] = signing
    else:
        payload.pop("signing", None)
    return payload


def sign_manifest(
    manifest: Mapping[str, Any],
    *,
    secret: str,
    key_id: str | None = None,
) -> dict[str, Any]:
    """Return a signed manifest copy without mutating the caller's object."""

    signed = copy.deepcopy(dict(manifest))
    signed["signing"] = {
        "algorithm": HMAC_SHA256,
        "key_id": key_id or "default",
    }
    payload = canonical_json_bytes(signing_payload(signed))
    signed["signing"]["signature"] = hmac_sha256_hex(secret, payload)
    return signed


def verify_manifest_signature(manifest: Mapping[str, Any], *, secret: str) -> bool:
    """Verify the HMAC signature embedded in a manifest."""

    signing = manifest.get("signing")
    if not isinstance(signing, Mapping):
        return False
    if signing.get("algorithm") != HMAC_SHA256:
        return False
    signature = signing.get("signature")
    if not isinstance(signature, str) or not signature:
        return False
    expected = hmac_sha256_hex(secret, canonical_json_bytes(signing_payload(manifest)))
    return hmac.compare_digest(signature, expected)
