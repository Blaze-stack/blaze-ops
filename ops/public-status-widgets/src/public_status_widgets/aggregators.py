"""Aggregation helpers for status and Chainlog events."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional


STATUS_META = {
    "operational": {
        "rank": 0,
        "label": "Operational",
        "message": "All monitored services are operational.",
        "color": "#2da44e",
    },
    "maintenance": {
        "rank": 1,
        "label": "Maintenance",
        "message": "One or more services are in maintenance.",
        "color": "#0969da",
    },
    "degraded": {
        "rank": 2,
        "label": "Degraded",
        "message": "One or more services are experiencing degraded performance.",
        "color": "#bf8700",
    },
    "partial_outage": {
        "rank": 3,
        "label": "Partial Outage",
        "message": "One or more services are partially unavailable.",
        "color": "#bc4c00",
    },
    "major_outage": {
        "rank": 4,
        "label": "Major Outage",
        "message": "A major service outage is active.",
        "color": "#cf222e",
    },
    "unknown": {
        "rank": 5,
        "label": "Unknown",
        "message": "Service status is unknown.",
        "color": "#6e7781",
    },
}

RESOLVED_EVENT_STATUSES = {"resolved", "closed", "completed", "cancelled", "canceled"}


def aggregate_status(
    status: Mapping[str, Any],
    events: Optional[Iterable[Mapping[str, Any]]] = None,
    max_incidents: int = 5,
) -> Dict[str, Any]:
    """Aggregate service and event inputs into a renderer-friendly payload."""

    services = [_normalize_service(service) for service in status.get("services", [])]
    counts = {name: 0 for name in STATUS_META}
    for service in services:
        counts[service["status"]] += 1

    summary = status.get("summary") if isinstance(status.get("summary"), Mapping) else {}
    explicit_summary_status = summary.get("status")
    overall_status = (
        explicit_summary_status
        if explicit_summary_status in STATUS_META
        else _worst_status(service["status"] for service in services)
    )
    meta = STATUS_META[overall_status]

    normalized_events = [_normalize_event(event) for event in events or []]
    normalized_events.sort(key=_event_sort_key, reverse=True)
    active_events = [event for event in normalized_events if is_active_event(event)]
    recent_events = normalized_events[: max(0, max_incidents)]

    uptime_values = [
        service["uptime"]
        for service in services
        if isinstance(service.get("uptime"), (int, float))
    ]
    uptime_average = (
        round(sum(uptime_values) / len(uptime_values), 3) if uptime_values else None
    )

    page = status.get("page") if isinstance(status.get("page"), Mapping) else {}
    title = str(page.get("name") or "Public Ops Status")
    summary_message = str(summary.get("message") or meta["message"])

    return {
        "title": title,
        "page_url": page.get("url"),
        "overall_status": overall_status,
        "overall_label": meta["label"],
        "overall_color": meta["color"],
        "summary": summary_message,
        "updated_at": status.get("updated_at") or _latest_timestamp(normalized_events),
        "services": services,
        "counts": counts,
        "uptime_average": uptime_average,
        "active_events": active_events,
        "active_incident_count": len(active_events),
        "recent_events": recent_events,
    }


def is_active_event(event: Mapping[str, Any]) -> bool:
    """Return whether a Chainlog event should be displayed as active."""

    status = str(event.get("status") or "").strip().lower()
    if status in RESOLVED_EVENT_STATUSES:
        return False
    if event.get("resolved_at"):
        return False
    return True


def slugify(value: str) -> str:
    """Create a filesystem- and URL-friendly slug."""

    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "item"


def _normalize_service(service: Mapping[str, Any]) -> Dict[str, Any]:
    status = str(service.get("status") or "unknown")
    if status not in STATUS_META:
        status = "unknown"
    uptime = service.get("uptime")
    latency = service.get("latency_ms")
    return {
        "name": str(service.get("name") or "Unnamed service"),
        "slug": slugify(str(service.get("name") or "service")),
        "status": status,
        "label": STATUS_META[status]["label"],
        "color": STATUS_META[status]["color"],
        "uptime": uptime if isinstance(uptime, (int, float)) else None,
        "latency_ms": latency if isinstance(latency, int) else None,
        "description": str(service.get("description") or ""),
    }


def _normalize_event(event: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "id": str(event.get("id") or ""),
        "type": str(event.get("type") or "incident").lower(),
        "service": str(event.get("service") or "All services"),
        "status": str(event.get("status") or "unknown").lower(),
        "severity": str(event.get("severity") or "unknown").lower(),
        "title": str(event.get("title") or "Untitled event"),
        "summary": str(event.get("summary") or ""),
        "started_at": event.get("started_at") or event.get("created_at"),
        "resolved_at": event.get("resolved_at") or event.get("ended_at"),
    }


def _worst_status(statuses: Iterable[str]) -> str:
    worst = "operational"
    for status in statuses:
        if status not in STATUS_META:
            status = "unknown"
        if STATUS_META[status]["rank"] > STATUS_META[worst]["rank"]:
            worst = status
    return worst


def _event_sort_key(event: Mapping[str, Any]) -> datetime:
    return _parse_timestamp(event.get("started_at")) or datetime.min.replace(tzinfo=timezone.utc)


def _latest_timestamp(events: Iterable[Mapping[str, Any]]) -> Optional[str]:
    timestamps = [
        event.get("started_at")
        for event in events
        if _parse_timestamp(event.get("started_at")) is not None
    ]
    if not timestamps:
        return None
    return max(timestamps, key=lambda value: _parse_timestamp(value) or datetime.min)


def _parse_timestamp(value: Any) -> Optional[datetime]:
    if not value:
        return None
    text = str(value)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed

