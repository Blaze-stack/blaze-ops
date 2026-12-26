import json
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional, Union

from ops_briefing_ai.models import EventCategory, EventSeverity, NormalizedEvent, SourceType

SEVERITY_WORDS = {
    EventSeverity.critical: ("critical", "sev1", "sev-1", "p0", "outage", "down"),
    EventSeverity.error: ("error", "failed", "failure", "unhealthy", "degraded", "incident"),
    EventSeverity.warning: ("warning", "warn", "pending", "retry", "slow"),
    EventSeverity.success: ("success", "healthy", "ok", "resolved", "passed", "complete"),
}


def load_json_records(path: Union[str, Path]) -> list[dict[str, Any]]:
    file_path = Path(path)
    text = file_path.read_text(encoding="utf-8")
    if file_path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    payload = json.loads(text)
    return extract_records(payload)


def extract_records(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("events", "items", "data", "results", "monitors", "jobs", "changes"):
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    return [payload]


def normalize_events(records: Iterable[dict[str, Any]], source: SourceType) -> list[NormalizedEvent]:
    return [normalize_event(record, source) for record in records]


def normalize_event(record: dict[str, Any], source: SourceType) -> NormalizedEvent:
    title = first_text(
        record,
        "title",
        "message",
        "name",
        "event",
        "type",
        "job",
        "monitor",
        default="Untitled event",
    )
    details = first_text(record, "details", "description", "body", "reason", "error", "summary")
    service = first_text(record, "service", "component", "app", "system", "target", "host")
    status = first_text(record, "status", "state", "health", "outcome", "result")
    timestamp = parse_timestamp(
        first_text(record, "timestamp", "time", "created_at", "createdAt", "updated_at", "date")
    )
    severity = infer_severity(record, title, details, status)
    category = infer_category(record, source, title, details, status)
    return NormalizedEvent(
        source=source,
        category=category,
        severity=severity,
        title=title,
        details=details,
        service=service,
        status=status,
        timestamp=timestamp,
        raw=record,
    )


def first_text(record: dict[str, Any], *keys: str, default: Optional[str] = None) -> Optional[str]:
    for key in keys:
        value = record.get(key)
        if value is None:
            continue
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, (int, float, bool)):
            return str(value)
    return default


def parse_timestamp(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(normalized)
    except ValueError:
        return None


def infer_severity(
    record: dict[str, Any], title: str, details: Optional[str], status: Optional[str]
) -> EventSeverity:
    explicit = first_text(record, "severity", "level", "priority")
    haystack = " ".join(value or "" for value in (explicit, title, details, status)).lower()
    for severity, words in SEVERITY_WORDS.items():
        if any(word in haystack for word in words):
            return severity
    return EventSeverity.info if haystack.strip() else EventSeverity.unknown


def infer_category(
    record: dict[str, Any],
    source: SourceType,
    title: str,
    details: Optional[str],
    status: Optional[str],
) -> EventCategory:
    explicit = first_text(record, "category", "kind", "type")
    haystack = " ".join(value or "" for value in (explicit, title, details, status)).lower()
    if source == SourceType.public_ops_status and status and status.lower() not in {"ok", "healthy"}:
        return EventCategory.unhealthy_monitor
    if any(word in haystack for word in ("incident", "outage", "degraded", "sev", "p0")):
        return EventCategory.incident
    if any(word in haystack for word in ("deploy", "change", "release", "migration", "rollout")):
        return EventCategory.change
    if any(word in haystack for word in ("job", "workflow", "task")) and any(
        word in haystack for word in ("failed", "failure", "error", "timeout")
    ):
        return EventCategory.failed_job
    if any(word in haystack for word in ("monitor", "check", "health")) and any(
        word in haystack for word in ("unhealthy", "down", "degraded", "failing")
    ):
        return EventCategory.unhealthy_monitor
    return EventCategory.other
