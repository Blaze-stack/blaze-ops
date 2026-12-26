"""Manifest creation helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping


MANIFEST_VERSION = "1.0"


def utc_now_iso() -> str:
    """Return a UTC timestamp formatted for manifests."""

    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def event_time_value(event: Mapping[str, Any]) -> str | None:
    """Return a likely event timestamp field as a string."""

    for key in ("timestamp", "created_at", "time", "occurred_at"):
        value = event.get(key)
        if isinstance(value, str) and value:
            return value
    data = event.get("data")
    if isinstance(data, Mapping):
        value = data.get("timestamp") or data.get("created_at")
        if isinstance(value, str) and value:
            return value
    return None


def event_time_bounds(events: list[Mapping[str, Any]]) -> tuple[str | None, str | None]:
    """Return lexicographic first and last timestamp values when present."""

    values = [value for event in events if (value := event_time_value(event))]
    if not values:
        return None, None
    return min(values), max(values)


def build_manifest(
    *,
    bundle_name: str,
    source: Mapping[str, Any],
    events: list[Mapping[str, Any]],
    events_sha256: str,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build unsigned manifest metadata for a snapshot bundle."""

    first_seen, last_seen = event_time_bounds(events)
    return {
        "manifest_version": MANIFEST_VERSION,
        "created_at": created_at or utc_now_iso(),
        "bundle": {
            "name": bundle_name,
            "format": "tar",
            "compression": "gzip",
        },
        "source": dict(source),
        "events": {
            "count": len(events),
            "content_path": "events.jsonl",
            "content_sha256": events_sha256,
            "first_event_time": first_seen,
            "last_event_time": last_seen,
        },
    }
