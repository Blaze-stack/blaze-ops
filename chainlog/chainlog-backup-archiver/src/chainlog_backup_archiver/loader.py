"""Load Chainlog events from local JSON and JSONL files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from .errors import ArchiverError


EVENT_KEYS = ("events", "items", "results", "data")


def _validate_event_objects(events: Iterable[Any]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for index, event in enumerate(events, start=1):
        if not isinstance(event, dict):
            raise ArchiverError(f"event {index} is not a JSON object")
        normalized.append(event)
    return normalized


def extract_events(payload: Any) -> list[dict[str, Any]]:
    """Extract event objects from common Chainlog feed response shapes."""

    if isinstance(payload, list):
        return _validate_event_objects(payload)

    if not isinstance(payload, dict):
        raise ArchiverError("event payload must be a JSON object or array")

    for key in EVENT_KEYS:
        value = payload.get(key)
        if isinstance(value, list):
            return _validate_event_objects(value)
        if isinstance(value, dict):
            nested = value.get("events")
            if isinstance(nested, list):
                return _validate_event_objects(nested)

    if any(key in payload for key in ("id", "type", "name", "timestamp", "created_at")):
        return _validate_event_objects([payload])

    raise ArchiverError("could not find events in JSON payload")


def load_json_events(path: str | Path) -> list[dict[str, Any]]:
    """Load events from a JSON file."""

    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ArchiverError(f"invalid JSON in {path}: {exc}") from exc
    return extract_events(payload)


def load_jsonl_events(path: str | Path) -> list[dict[str, Any]]:
    """Load newline-delimited event objects from a JSONL or NDJSON file."""

    events: list[dict[str, Any]] = []
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            event = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ArchiverError(f"invalid JSONL at {path}:{line_number}: {exc}") from exc
        if not isinstance(event, dict):
            raise ArchiverError(f"event at {path}:{line_number} is not a JSON object")
        events.append(event)
    return events


def load_events_from_file(path: str | Path) -> list[dict[str, Any]]:
    """Load events from JSON, JSONL, or NDJSON based on file extension."""

    event_path = Path(path)
    if not event_path.exists():
        raise ArchiverError(f"source file does not exist: {event_path}")
    if event_path.suffix.lower() in {".jsonl", ".ndjson"}:
        return load_jsonl_events(event_path)
    return load_json_events(event_path)
