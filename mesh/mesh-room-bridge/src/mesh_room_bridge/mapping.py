from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Mapping

from .clients import IntegrityResult, message_id, message_text
from .config import MeshRoomConfig
from .redaction import Redactor


@dataclass(frozen=True)
class MappedMeshEvent:
    event: dict[str, Any]
    dedupe_keys: tuple[str, ...]
    message_hash: str


def map_mesh_message_to_chainlog_event(
    *,
    room: MeshRoomConfig,
    message: Mapping[str, Any],
    integrity: IntegrityResult,
    redactor: Redactor,
    source: str,
    observed_at: datetime | None = None,
) -> MappedMeshEvent:
    observed = observed_at or datetime.now(timezone.utc)
    raw_text = message_text(message)
    redacted = redactor.redact_text(raw_text)
    actor = redactor.redact_text(_actor_label(message)).text if _actor_label(message) else None
    msg_id = message_id(message)
    occurred_at = _string_or_none(message.get("created_at")) or _string_or_none(message.get("timestamp")) or observed.isoformat()
    dedupe_keys = _dedupe_keys(room.id, msg_id, integrity.message_hash)
    event_id = "mesh-" + hashlib.sha256("|".join(dedupe_keys).encode("utf-8")).hexdigest()[:24]
    summary_actor = f"{actor}: " if actor else ""
    summary = f"[{room.label}] {summary_actor}{redacted.text}"

    event = {
        "id": event_id,
        "type": "mesh.message",
        "source": source,
        "occurred_at": occurred_at,
        "observed_at": observed.isoformat(),
        "public_safe": True,
        "summary": summary,
        "room": {
            "id": room.id,
            "name": room.name,
        },
        "actor": actor,
        "message": {
            "id": msg_id,
            "hash": integrity.message_hash,
            "hash_algorithm": "sha256",
            "hash_verified": integrity.hash_verified,
            "signature_verified": integrity.signature_verified,
            "integrity_notes": list(integrity.reasons),
            "text": redacted.text,
            "truncated": redacted.truncated,
        },
        "redactions": {
            "patterns": list(redacted.matched_patterns),
            "count": redacted.count,
        },
        "metadata": {
            "bridge": "mesh-room-bridge",
            "dedupe_keys": list(dedupe_keys),
        },
    }
    return MappedMeshEvent(event=event, dedupe_keys=dedupe_keys, message_hash=integrity.message_hash)


def map_chainlog_event_to_mesh_summary(
    event: Mapping[str, Any],
    *,
    redactor: Redactor,
    prefix: str = "Chainlog",
    max_chars: int = 900,
) -> str:
    event_type = _string_or_none(event.get("type")) or "event"
    source = _string_or_none(event.get("source")) or "unknown"
    summary = (
        _string_or_none(event.get("summary"))
        or _string_or_none(event.get("title"))
        or _string_or_none(event.get("message"))
        or _safe_json(event)
    )
    text = redactor.redact_text(f"{prefix} {event_type} from {source}: {summary}").text
    if len(text) > max_chars:
        text = text[:max_chars].rstrip() + "... [TRUNCATED]"
    return text


def chainlog_dedupe_keys(event: Mapping[str, Any]) -> tuple[str, ...]:
    event_id = _string_or_none(event.get("id")) or _string_or_none(event.get("event_id"))
    serialized = _safe_json(event)
    hash_key = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    keys = [f"chainlog:hash:{hash_key}"]
    if event_id:
        keys.insert(0, f"chainlog:id:{event_id}")
    return tuple(keys)


def _dedupe_keys(room_id: str, msg_id: str | None, message_hash: str) -> tuple[str, ...]:
    keys = [f"mesh:{room_id}:hash:{message_hash}"]
    if msg_id:
        keys.insert(0, f"mesh:{room_id}:id:{msg_id}")
    return tuple(keys)


def _actor_label(message: Mapping[str, Any]) -> str | None:
    for key in ("actor", "author", "sender", "user"):
        value = message.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, Mapping):
            for nested_key in ("name", "username", "display_name", "id"):
                nested = value.get(nested_key)
                if isinstance(nested, str) and nested.strip():
                    return nested.strip()
    return None


def _string_or_none(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _safe_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)

