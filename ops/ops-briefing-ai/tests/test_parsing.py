from ops_briefing_ai.models import EventCategory, EventSeverity, SourceType
from ops_briefing_ai.parsing import extract_records, normalize_event


def test_extract_records_from_common_envelopes():
    assert extract_records({"events": [{"title": "one"}]}) == [{"title": "one"}]
    assert extract_records({"api": "status", "status": "degraded"}) == [
        {"api": "status", "status": "degraded"}
    ]


def test_normalize_incident_event():
    event = normalize_event(
        {
            "type": "incident",
            "severity": "critical",
            "service": "edge-router",
            "title": "P0 outage on edge-router",
            "status": "degraded",
        },
        SourceType.chainlog,
    )

    assert event.category == EventCategory.incident
    assert event.severity == EventSeverity.critical
    assert event.service == "edge-router"


def test_public_status_non_healthy_becomes_unhealthy_monitor():
    event = normalize_event(
        {"name": "public API", "status": "degraded"},
        SourceType.public_ops_status,
    )

    assert event.category == EventCategory.unhealthy_monitor
    assert event.severity == EventSeverity.error

