from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Union

from fastapi import FastAPI, Query, Request, status

from .models import EventCreate, EventRecord, EventsResponse, HealthResponse, VerifyResponse
from .storage import SQLiteChainlogStore


DEFAULT_DB_PATH = Path("data") / "chainlog.sqlite3"


def get_store(request: Request) -> SQLiteChainlogStore:
    store = getattr(request.app.state, "store", None)
    if store is None:
        store = SQLiteChainlogStore(request.app.state.database_path)
        request.app.state.store = store
    return store


def create_app(db_path: Optional[Union[str, Path]] = None) -> FastAPI:
    database_path = Path(db_path or os.getenv("CHAINLOG_DB_PATH", DEFAULT_DB_PATH))

    app = FastAPI(
        title="Public Chainlog Server",
        version="0.1.0",
        summary="Append-only public event hash chain service.",
    )
    app.state.database_path = database_path

    @app.get("/health", response_model=HealthResponse)
    def health(request: Request) -> HealthResponse:
        get_store(request)
        return HealthResponse(
            status="ok",
            storage="sqlite",
            database=str(database_path),
        )

    @app.post("/events", response_model=EventRecord, status_code=status.HTTP_201_CREATED)
    def append_event(event: EventCreate, request: Request) -> EventRecord:
        return get_store(request).append_event(
            kind=event.kind,
            message=event.message,
            actor=event.actor,
            metadata=event.metadata,
        )

    @app.get("/events", response_model=EventsResponse)
    def get_events(
        request: Request,
        limit: int = Query(default=100, ge=1, le=1000),
    ) -> EventsResponse:
        events = get_store(request).list_events(limit=limit)
        return EventsResponse(count=len(events), events=events)

    @app.get("/verify", response_model=VerifyResponse)
    def verify(request: Request) -> VerifyResponse:
        return get_store(request).verify_chain()

    return app


app = create_app()
