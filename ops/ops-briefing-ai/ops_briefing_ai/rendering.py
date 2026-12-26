import json

from ops_briefing_ai.models import Briefing, NormalizedEvent


def render_markdown(briefing: Briefing) -> str:
    lines = [
        f"# {briefing.title}",
        "",
        f"Generated: {briefing.generated_at.isoformat()}",
        "",
        "## Summary",
        briefing.summary,
        "",
    ]
    lines.extend(render_section("Incidents", briefing.incidents))
    lines.extend(render_section("Changes", briefing.changes))
    lines.extend(render_section("Failed Jobs", briefing.failed_jobs))
    lines.extend(render_section("Unhealthy Monitors", briefing.unhealthy_monitors))
    lines.append("## Next Actions")
    lines.extend(f"- {action}" for action in briefing.next_actions)
    lines.append("")
    lines.append("## Sources")
    if briefing.source_counts:
        lines.extend(f"- {source}: {count}" for source, count in sorted(briefing.source_counts.items()))
    else:
        lines.append("- none: 0")
    return "\n".join(lines).strip() + "\n"


def render_json(briefing: Briefing) -> str:
    return json.dumps(briefing.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"


def render_section(title: str, events: list[NormalizedEvent]) -> list[str]:
    lines = [f"## {title}"]
    if not events:
        lines.extend(["- None detected.", ""])
        return lines
    for event in events:
        parts = [f"**{event.severity.value}**", event.title]
        if event.service:
            parts.append(f"({event.service})")
        if event.status:
            parts.append(f"- {event.status}")
        lines.append("- " + " ".join(parts))
        if event.details:
            lines.append(f"  - {event.details}")
    lines.append("")
    return lines
