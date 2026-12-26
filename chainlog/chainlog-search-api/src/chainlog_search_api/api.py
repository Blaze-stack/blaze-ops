from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Optional

from fastapi import Depends, FastAPI, Query
from fastapi.responses import StreamingResponse

from .config import Settings, get_settings
from .models import Event, SyncResult
from .storage import EventStore
from .sync import sync_once


def get_store(settings: Settings = Depends(get_settings)) -> EventStore:
    return EventStore(settings.sqlite_path)


def create_app() -> FastAPI:
    app = FastAPI(
        title="Chainlog Search API",
        version="0.1.0",
        description="Public searchable mirror APIs for Chainlog Server events.",
    )

    @app.get("/health")
    def health(
        settings: Settings = Depends(get_settings),
        store: EventStore = Depends(get_store),
    ) -> dict[str, object]:
        return {
            "ok": True,
            "chainlog_url": settings.chainlog_url_text,
            "sqlite_path": str(settings.sqlite_path),
            "events": store.count(),
            "fts_enabled": store.fts_enabled,
        }

    @app.post("/sync", response_model=SyncResult)
    async def sync_now(
        settings: Settings = Depends(get_settings),
        store: EventStore = Depends(get_store),
    ) -> SyncResult:
        return await sync_once(settings, store)

    @app.get("/events", response_model=list[Event])
    def events(
        limit: int = Query(100, ge=1, le=1000),
        offset: int = Query(0, ge=0),
        kind: Optional[str] = None,
        store: EventStore = Depends(get_store),
    ) -> list[Event]:
        return store.list_events(limit=limit, offset=offset, kind=kind)

    @app.get("/search", response_model=list[Event])
    def search(
        q: str = Query(..., min_length=1),
        limit: int = Query(100, ge=1, le=1000),
        offset: int = Query(0, ge=0),
        store: EventStore = Depends(get_store),
    ) -> list[Event]:
        return store.search(q, limit=limit, offset=offset)

    @app.get("/timeline")
    def timeline(
        limit: int = Query(100, ge=1, le=1000),
        store: EventStore = Depends(get_store),
    ) -> list[dict[str, object]]:
        return store.timeline(limit=limit)

    @app.get("/export.jsonl")
    def export_jsonl(store: EventStore = Depends(get_store)) -> StreamingResponse:
        def lines() -> Iterator[str]:
            for event in store.iter_events():
                yield f"{json.dumps(event.model_dump(mode='json'), sort_keys=True)}\n"

        return StreamingResponse(lines(), media_type="application/x-ndjson")

    return app


app = create_app()
