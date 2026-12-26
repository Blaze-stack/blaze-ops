from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import json
import os
from typing import Any, Mapping
from urllib.parse import quote

from .http import HttpResponse, HttpTransport, UrllibTransport


HASH_FIELDS = ("sha256", "hash", "content_hash", "message_hash")
SIGNATURE_FIELDS = ("signature", "hmac_sha256")
CONTENT_FIELDS = ("text", "content", "body", "message")
ID_FIELDS = ("id", "message_id", "uuid")


@dataclass(frozen=True)
class IntegrityResult:
    message_hash: str
    hash_verified: bool | None
    signature_verified: bool | None
    reasons: tuple[str, ...] = ()


class MeshRelayClient:
    def __init__(
        self,
        base_url: str,
        *,
        token_env: str | None = None,
        timeout_seconds: float = 10.0,
        signature_secret_env: str | None = None,
        transport: HttpTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token_env = token_env
        self.timeout_seconds = timeout_seconds
        self.signature_secret_env = signature_secret_env
        self.transport = transport or UrllibTransport()

    def list_room_messages(self, room_id: str, *, since: str | None = None, limit: int | None = None) -> list[dict[str, Any]]:
        response = self.transport.request(
            "GET",
            f"{self.base_url}/rooms/{quote(room_id, safe='')}/messages",
            headers=self._headers(),
            params={"since": since, "limit": limit},
            timeout=self.timeout_seconds,
        )
        return _extract_items(response, "messages")

    def post_room_message(
        self,
        room_id: str,
        text: str,
        *,
        metadata: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        response = self.transport.request(
            "POST",
            f"{self.base_url}/rooms/{quote(room_id, safe='')}/messages",
            headers=self._headers(),
            json_body={"text": text, "metadata": dict(metadata or {})},
            timeout=self.timeout_seconds,
        )
        return response.data if isinstance(response.data, dict) else {"ok": True}

    def verify_message(self, message: Mapping[str, Any]) -> IntegrityResult:
        secret = os.environ.get(self.signature_secret_env) if self.signature_secret_env else None
        return verify_mesh_message(message, signature_secret=secret)

    def _headers(self) -> dict[str, str]:
        headers = {"User-Agent": "mesh-room-bridge/0.1"}
        token = os.environ.get(self.token_env) if self.token_env else None
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers


class ChainlogClient:
    def __init__(
        self,
        base_url: str,
        *,
        token_env: str | None = None,
        ingest_path: str = "/events",
        poll_path: str = "/events",
        timeout_seconds: float = 10.0,
        transport: HttpTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token_env = token_env
        self.ingest_path = ingest_path
        self.poll_path = poll_path
        self.timeout_seconds = timeout_seconds
        self.transport = transport or UrllibTransport()

    def publish_event(self, event: Mapping[str, Any]) -> dict[str, Any]:
        response = self.transport.request(
            "POST",
            f"{self.base_url}{self.ingest_path}",
            headers=self._headers(),
            json_body=dict(event),
            timeout=self.timeout_seconds,
        )
        return response.data if isinstance(response.data, dict) else {"ok": True}

    def list_events(
        self,
        *,
        since: str | None = None,
        event_types: tuple[str, ...] = (),
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        response = self.transport.request(
            "GET",
            f"{self.base_url}{self.poll_path}",
            headers=self._headers(),
            params={"since": since, "type": list(event_types), "limit": limit},
            timeout=self.timeout_seconds,
        )
        return _extract_items(response, "events")

    def _headers(self) -> dict[str, str]:
        headers = {"User-Agent": "mesh-room-bridge/0.1"}
        token = os.environ.get(self.token_env) if self.token_env else None
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers


def verify_mesh_message(message: Mapping[str, Any], *, signature_secret: str | None = None) -> IntegrityResult:
    body = canonical_message_bytes(message)
    computed = hashlib.sha256(body).hexdigest()
    reasons: list[str] = []

    claimed_hash = _first_string(message, HASH_FIELDS)
    hash_verified: bool | None = None
    if claimed_hash:
        normalized_claim = normalize_digest(claimed_hash)
        hash_verified = normalized_claim == computed
        if not hash_verified:
            reasons.append("hash_mismatch")

    claimed_signature = _first_string(message, SIGNATURE_FIELDS)
    signature_verified: bool | None = None
    if claimed_signature:
        if signature_secret:
            expected = hmac.new(signature_secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
            signature_verified = hmac.compare_digest(normalize_digest(claimed_signature), expected)
            if not signature_verified:
                reasons.append("signature_mismatch")
        else:
            reasons.append("signature_present_without_secret")

    return IntegrityResult(
        message_hash=computed,
        hash_verified=hash_verified,
        signature_verified=signature_verified,
        reasons=tuple(reasons),
    )


def canonical_message_bytes(message: Mapping[str, Any]) -> bytes:
    for field in CONTENT_FIELDS:
        value = message.get(field)
        if value is not None:
            return _canonical_json(value).encode("utf-8")

    clean = {
        key: value
        for key, value in message.items()
        if key not in set(HASH_FIELDS + SIGNATURE_FIELDS)
    }
    return _canonical_json(clean).encode("utf-8")


def message_id(message: Mapping[str, Any]) -> str | None:
    return _first_string(message, ID_FIELDS)


def message_text(message: Mapping[str, Any]) -> str:
    for field in CONTENT_FIELDS:
        value = message.get(field)
        if value is None:
            continue
        if isinstance(value, str):
            return value
        return _canonical_json(value)
    return _canonical_json(message)


def normalize_digest(value: str) -> str:
    cleaned = value.strip()
    if ":" in cleaned:
        cleaned = cleaned.split(":", 1)[1]
    if "=" in cleaned:
        cleaned = cleaned.split("=", 1)[1]
    return cleaned.lower()


def _canonical_json(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _first_string(message: Mapping[str, Any], fields: tuple[str, ...]) -> str | None:
    for field in fields:
        value = message.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _extract_items(response: HttpResponse, preferred_key: str) -> list[dict[str, Any]]:
    data = response.data
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        for key in (preferred_key, "items", "data", "results"):
            value = data.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
    return []

