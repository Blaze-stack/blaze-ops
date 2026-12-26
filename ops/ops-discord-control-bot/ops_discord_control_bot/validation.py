from __future__ import annotations

import json
import re
from typing import Any

SAFE_EDGEPOWER_KINDS = frozenset({"echo", "sha256", "sleep", "checksum"})
ROOM_RE = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


def parse_payload_json(payload_json: str) -> dict[str, Any]:
    try:
        payload = json.loads(payload_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"payload_json must be valid JSON: {exc.msg}") from exc
    if not isinstance(payload, dict):
        raise ValueError("payload_json must decode to a JSON object")
    return payload


def validate_edgepower_job(kind: str, payload_json: str) -> dict[str, Any]:
    normalized_kind = kind.strip().lower()
    if normalized_kind not in SAFE_EDGEPOWER_KINDS:
        allowed = ", ".join(sorted(SAFE_EDGEPOWER_KINDS))
        raise ValueError(f"kind must be one of: {allowed}")
    return parse_payload_json(payload_json)


def validate_room(room: str) -> str:
    normalized_room = room.strip()
    if not ROOM_RE.fullmatch(normalized_room):
        raise ValueError(
            "room must be 1-80 characters and contain only letters, numbers, dot, underscore, or dash"
        )
    return normalized_room


def validate_mesh_message(message: str) -> str:
    normalized_message = message.strip()
    if not normalized_message:
        raise ValueError("message cannot be empty")
    if len(normalized_message) > 1800:
        raise ValueError("message must be 1800 characters or fewer")
    return normalized_message
