from pathlib import Path
from typing import Optional

import httpx

from ops_briefing_ai.models import SourceType
from ops_briefing_ai.parsing import extract_records, load_json_records, normalize_events


async def fetch_url(url: str, timeout: float) -> list[dict]:
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.get(url)
        response.raise_for_status()
        return extract_records(response.json())


async def collect_events(
    *,
    chainlog_events_url: Optional[str],
    public_ops_status_url: Optional[str],
    edgepower_events_url: Optional[str],
    files: list[str],
    inline_events: list[dict],
    timeout: float,
):
    events = []
    if chainlog_events_url:
        events.extend(normalize_events(await fetch_url(chainlog_events_url, timeout), SourceType.chainlog))
    if public_ops_status_url:
        records = await fetch_url(public_ops_status_url, timeout)
        events.extend(normalize_events(records, SourceType.public_ops_status))
    if edgepower_events_url:
        events.extend(normalize_events(await fetch_url(edgepower_events_url, timeout), SourceType.edgepower))
    for file_name in files:
        records = load_json_records(Path(file_name))
        events.extend(normalize_events(records, SourceType.local))
    if inline_events:
        events.extend(normalize_events(inline_events, SourceType.local))
    return events
