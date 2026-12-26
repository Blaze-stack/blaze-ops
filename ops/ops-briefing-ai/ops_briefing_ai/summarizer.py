from collections import Counter
from typing import Optional

from ops_briefing_ai.models import Briefing, EventCategory, EventSeverity, NormalizedEvent

MAX_ITEMS = 8


def build_briefing(
    events: list[NormalizedEvent],
    title: str = "Ops Briefing",
    llm_summary: Optional[str] = None,
) -> Briefing:
    incidents = top_events(events, EventCategory.incident)
    changes = top_events(events, EventCategory.change)
    failed_jobs = top_events(events, EventCategory.failed_job)
    unhealthy_monitors = top_events(events, EventCategory.unhealthy_monitor)
    source_counts = dict(Counter(event.source.value for event in events))
    summary = llm_summary or rule_summary(incidents, changes, failed_jobs, unhealthy_monitors)
    return Briefing(
        title=title,
        summary=summary,
        incidents=incidents,
        changes=changes,
        failed_jobs=failed_jobs,
        unhealthy_monitors=unhealthy_monitors,
        next_actions=next_actions(incidents, failed_jobs, unhealthy_monitors),
        source_counts=source_counts,
        llm_used=bool(llm_summary),
    )


def top_events(events: list[NormalizedEvent], category: EventCategory) -> list[NormalizedEvent]:
    ranked = [event for event in events if event.category == category]
    return sorted(ranked, key=event_sort_key)[:MAX_ITEMS]


def event_sort_key(event: NormalizedEvent) -> tuple[int, str]:
    severity_rank = {
        EventSeverity.critical: 0,
        EventSeverity.error: 1,
        EventSeverity.warning: 2,
        EventSeverity.info: 3,
        EventSeverity.success: 4,
        EventSeverity.unknown: 5,
    }
    timestamp = event.timestamp.isoformat() if event.timestamp else ""
    return severity_rank[event.severity], timestamp


def rule_summary(
    incidents: list[NormalizedEvent],
    changes: list[NormalizedEvent],
    failed_jobs: list[NormalizedEvent],
    unhealthy_monitors: list[NormalizedEvent],
) -> str:
    hot = len(incidents) + len(failed_jobs) + len(unhealthy_monitors)
    if hot == 0:
        return f"No active incidents, failed jobs, or unhealthy monitors found. {len(changes)} change(s) noted."
    parts = []
    if incidents:
        parts.append(f"{len(incidents)} incident(s)")
    if failed_jobs:
        parts.append(f"{len(failed_jobs)} failed job(s)")
    if unhealthy_monitors:
        parts.append(f"{len(unhealthy_monitors)} unhealthy monitor(s)")
    if changes:
        parts.append(f"{len(changes)} change(s)")
    return "Ops attention needed: " + ", ".join(parts) + "."


def next_actions(
    incidents: list[NormalizedEvent],
    failed_jobs: list[NormalizedEvent],
    unhealthy_monitors: list[NormalizedEvent],
) -> list[str]:
    actions: list[str] = []
    for event in incidents[:3]:
        target = event.service or event.title
        actions.append(f"Confirm owner and mitigation status for incident: {target}.")
    for event in failed_jobs[:3]:
        target = event.service or event.title
        actions.append(f"Review failed job logs and retry policy for: {target}.")
    for event in unhealthy_monitors[:3]:
        target = event.service or event.title
        actions.append(f"Check monitor signal, dependency health, and escalation path for: {target}.")
    return actions or ["Continue monitoring; no immediate action detected by local rules."]
