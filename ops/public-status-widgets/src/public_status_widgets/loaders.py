"""Input loaders for local Public Ops Status and Chainlog JSON files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, MutableMapping


class JsonLoadError(ValueError):
    """Raised when an input JSON file is unreadable or has an invalid shape."""


STATUS_ALIASES = {
    "ok": "operational",
    "up": "operational",
    "healthy": "operational",
    "green": "operational",
    "operational": "operational",
    "maintenance": "maintenance",
    "scheduled_maintenance": "maintenance",
    "scheduled maintenance": "maintenance",
    "degraded": "degraded",
    "degraded_performance": "degraded",
    "degraded performance": "degraded",
    "yellow": "degraded",
    "partial_outage": "partial_outage",
    "partial outage": "partial_outage",
    "partial": "partial_outage",
    "orange": "partial_outage",
    "major_outage": "major_outage",
    "major outage": "major_outage",
    "down": "major_outage",
    "red": "major_outage",
    "unknown": "unknown",
}


def load_json(path: str | Path) -> Dict[str, Any]:
    """Load a JSON object from disk."""

    json_path = Path(path)
    try:
        with json_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise JsonLoadError(f"Could not read {json_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise JsonLoadError(f"Could not parse {json_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise JsonLoadError(f"{json_path} must contain a JSON object")
    return data


def normalize_status(value: Any) -> str:
    """Normalize a status value into the supported status vocabulary."""

    if value is None:
        return "unknown"
    key = str(value).strip().lower().replace("-", "_")
    return STATUS_ALIASES.get(key, "unknown")


def load_status(path: str | Path) -> Dict[str, Any]:
    """Load and validate a status JSON file."""

    data = load_json(path)
    services = data.get("services")
    if not isinstance(services, list):
        raise JsonLoadError("status JSON must include a services array")

    normalized_services: List[Dict[str, Any]] = []
    for index, service in enumerate(services):
        if not isinstance(service, MutableMapping):
            raise JsonLoadError(f"services[{index}] must be an object")
        name = str(service.get("name", "")).strip()
        if not name:
            raise JsonLoadError(f"services[{index}] must include a non-empty name")
        normalized = dict(service)
        normalized["name"] = name
        normalized["status"] = normalize_status(service.get("status"))
        if "uptime" in normalized and normalized["uptime"] is not None:
            normalized["uptime"] = _coerce_float(
                normalized["uptime"], f"services[{index}].uptime"
            )
        if "latency_ms" in normalized and normalized["latency_ms"] is not None:
            normalized["latency_ms"] = _coerce_int(
                normalized["latency_ms"], f"services[{index}].latency_ms"
            )
        normalized_services.append(normalized)

    page = data.get("page") if isinstance(data.get("page"), MutableMapping) else {}
    summary = data.get("summary") if isinstance(data.get("summary"), MutableMapping) else {}

    return {
        "page": dict(page),
        "updated_at": data.get("updated_at") or data.get("last_updated"),
        "summary": {
            **dict(summary),
            "status": normalize_status(summary.get("status"))
            if summary.get("status") is not None
            else None,
        },
        "services": normalized_services,
    }


def load_events(path: str | Path | None) -> List[Dict[str, Any]]:
    """Load and validate a Chainlog-style events JSON file.

    Passing ``None`` returns an empty event list, which is useful for pages that
    only publish service status.
    """

    if path is None:
        return []

    json_path = Path(path)
    try:
        with json_path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except OSError as exc:
        raise JsonLoadError(f"Could not read {json_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise JsonLoadError(f"Could not parse {json_path}: {exc}") from exc

    if isinstance(raw, list):
        events: Iterable[Any] = raw
    elif isinstance(raw, dict) and isinstance(raw.get("events"), list):
        events = raw["events"]
    else:
        raise JsonLoadError("events JSON must be an array or an object with an events array")

    normalized_events: List[Dict[str, Any]] = []
    for index, event in enumerate(events):
        if not isinstance(event, MutableMapping):
            raise JsonLoadError(f"events[{index}] must be an object")
        title = str(event.get("title", "")).strip()
        if not title:
            raise JsonLoadError(f"events[{index}] must include a non-empty title")
        normalized = dict(event)
        normalized["title"] = title
        normalized["id"] = str(event.get("id") or f"event-{index + 1}")
        normalized["type"] = str(event.get("type") or "incident").strip().lower()
        normalized["status"] = str(event.get("status") or "unknown").strip().lower()
        normalized["severity"] = str(event.get("severity") or "unknown").strip().lower()
        if normalized.get("service") is not None:
            normalized["service"] = str(normalized["service"]).strip()
        normalized_events.append(normalized)

    return normalized_events


def _coerce_float(value: Any, field_name: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise JsonLoadError(f"{field_name} must be a number") from exc


def _coerce_int(value: Any, field_name: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise JsonLoadError(f"{field_name} must be an integer") from exc

