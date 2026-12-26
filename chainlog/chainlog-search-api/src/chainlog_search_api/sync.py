from __future__ import annotations

import asyncio
from typing import Any, Optional

import httpx

from .config import Settings
from .models import SyncResult, normalize_event
from .storage import EventStore


class ChainlogClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def fetch_events(self, since: Optional[int] = None) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        async with httpx.AsyncClient(
            base_url=self.settings.chainlog_url_text,
            timeout=self.settings.http_timeout_seconds,
        ) as client:
            for page in range(1, self.settings.sync_max_pages + 1):
                params: dict[str, object] = {
                    "page": page,
                    "limit": self.settings.sync_page_limit,
                }
                if since is not None:
                    params["since"] = since
                response = await client.get("/events", params=params)
                response.raise_for_status()
                payload = response.json()
                page_events = self._extract_events(payload)
                events.extend(page_events)
                if len(page_events) < self.settings.sync_page_limit:
                    break
        return events

    def _extract_events(self, payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if isinstance(payload, dict):
            for key in ("events", "items", "data"):
                value = payload.get(key)
                if isinstance(value, list):
                    return [item for item in value if isinstance(item, dict)]
        return []


async def sync_once(settings: Settings, store: EventStore) -> SyncResult:
    client = ChainlogClient(settings)
    raw_events = await client.fetch_events(since=store.latest_sequence())
    normalized = [normalize_event(raw) for raw in raw_events]
    inserted, updated = store.upsert_events(normalized)
    pages = 0 if not raw_events else (len(raw_events) + settings.sync_page_limit - 1) // settings.sync_page_limit
    return SyncResult(
        fetched=len(raw_events),
        inserted=inserted,
        updated=updated,
        pages=pages,
        fts_enabled=store.fts_enabled,
    )


async def run_sync_loop(settings: Settings, store: EventStore) -> None:
    while True:
        await sync_once(settings, store)
        await asyncio.sleep(settings.sync_interval_seconds)
