from ops_briefing_ai.models import EventCategory, EventSeverity, NormalizedEvent, SourceType
from ops_briefing_ai.summarizer import build_briefing


def event(title: str, category: EventCategory, severity: EventSeverity = EventSeverity.error):
    return NormalizedEvent(
        source=SourceType.local,
        category=category,
        severity=severity,
        title=title,
        service=title.lower().replace(" ", "-"),
    )


def test_rule_based_briefing_groups_events_and_actions():
    briefing = build_briefing(
        [
            event("API outage", EventCategory.incident, EventSeverity.critical),
            event("Backup failed", EventCategory.failed_job),
            event("Release deployed", EventCategory.change, EventSeverity.success),
            event("Ping monitor down", EventCategory.unhealthy_monitor),
        ],
        title="Morning Ops",
    )

    assert briefing.title == "Morning Ops"
    assert "Ops attention needed" in briefing.summary
    assert len(briefing.incidents) == 1
    assert len(briefing.failed_jobs) == 1
    assert len(briefing.unhealthy_monitors) == 1
    assert len(briefing.next_actions) == 3


def test_llm_summary_marks_llm_used():
    briefing = build_briefing([], llm_summary="Two sentence LLM summary.")

    assert briefing.summary == "Two sentence LLM summary."
    assert briefing.llm_used is True

