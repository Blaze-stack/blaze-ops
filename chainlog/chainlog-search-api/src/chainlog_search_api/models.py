from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class Event(BaseModel):
    sequence: Optional[int] = None
    hash: str
    timestamp: datetime
    kind: str = "event"
    message: str = ""
    actor: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)


class SyncResult(BaseModel):
    fetched: int
    inserted: int
    updated: int
    pages: int
    fts_enabled: bool


def parse_timestamp(value: Any) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        parsed = datetime.fromtimestamp(value, timezone.utc)
    elif isinstance(value, str):
        text = value.strip()
        if text.endswith("Z"):
            text = f"{text[:-1]}+00:00"
        parsed = datetime.fromisoformat(text)
    else:
        parsed = datetime.now(timezone.utc)

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def normalize_event(raw: dict[str, Any]) -> Event:
    sequence = raw.get("sequence", raw.get("seq", raw.get("index")))
    hash_value = raw.get("hash", raw.get("event_hash", raw.get("id")))
    timestamp = raw.get("timestamp", raw.get("time", raw.get("created_at")))
    kind = raw.get("kind", raw.get("type", "event"))
    message = raw.get("message", raw.get("body", raw.get("text", "")))
    actor = raw.get("actor", raw.get("user", raw.get("source")))

    metadata = raw.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}

    known_keys = {
        "sequence",
        "seq",
        "index",
        "hash",
        "event_hash",
        "id",
        "timestamp",
        "time",
        "created_at",
        "kind",
        "type",
        "message",
        "body",
        "text",
        "actor",
        "user",
        "source",
        "metadata",
    }
    for key, value in raw.items():
        if key not in known_keys:
            metadata.setdefault(key, value)

    if sequence is not None:
        sequence = int(sequence)
    if not hash_value:
        raise ValueError("event is missing hash/id")

    return Event(
        sequence=sequence,
        hash=str(hash_value),
        timestamp=parse_timestamp(timestamp),
        kind=str(kind or "event"),
        message=str(message or ""),
        actor=str(actor) if actor is not None else None,
        metadata=metadata,
    )
