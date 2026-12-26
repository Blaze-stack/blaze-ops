from __future__ import annotations

from collections import defaultdict
from contextlib import asynccontextmanager
from typing import Annotated, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.storage import MessageStore, normalize_room


class MessageCreate(BaseModel):
    sender: str = Field(min_length=1, max_length=80)
    content: str = Field(min_length=1, max_length=4000)


class ConnectionManager:
    def __init__(self) -> None:
        self._rooms: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, room: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._rooms[room].add(websocket)

    def disconnect(self, room: str, websocket: WebSocket) -> None:
        self._rooms[room].discard(websocket)
        if not self._rooms[room]:
            self._rooms.pop(room, None)

    async def broadcast(self, room: str, payload: dict) -> None:
        stale: list[WebSocket] = []
        for websocket in list(self._rooms.get(room, set())):
            try:
                await websocket.send_json(payload)
            except RuntimeError:
                stale.append(websocket)
        for websocket in stale:
            self.disconnect(room, websocket)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.settings = settings
    app.state.store = MessageStore(settings.sqlite_path)
    app.state.connections = ConnectionManager()
    yield


app = FastAPI(
    title="Mesh Relay",
    description="A small HTTP/WebSocket relay with SQLite append-only room logs.",
    version="0.1.0",
    lifespan=lifespan,
)


def store_dep() -> MessageStore:
    return app.state.store


def settings_dep() -> Settings:
    return app.state.settings


def require_post_secret(
    settings: Annotated[Settings, Depends(settings_dep)],
    authorization: Annotated[Optional[str], Header()] = None,
    x_mesh_relay_secret: Annotated[Optional[str], Header()] = None,
) -> None:
    if not settings.post_shared_secret:
        return
    bearer = None
    if authorization and authorization.lower().startswith("bearer "):
        bearer = authorization[7:].strip()
    if settings.post_shared_secret not in {bearer, x_mesh_relay_secret}:
        raise HTTPException(status_code=401, detail="valid post secret required")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "mesh-relay"}


@app.post("/rooms/{room}/messages", status_code=201)
async def post_message(
    room: str,
    payload: MessageCreate,
    _: Annotated[None, Depends(require_post_secret)],
    store: Annotated[MessageStore, Depends(store_dep)],
) -> dict:
    try:
        normalized_room = normalize_room(room)
        msg = store.append_message(normalized_room, payload.sender, payload.content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    body = msg.to_dict()
    await app.state.connections.broadcast(normalized_room, {"type": "message", "message": body})
    return body


@app.get("/rooms/{room}/messages")
def get_messages(
    room: str,
    store: Annotated[MessageStore, Depends(store_dep)],
    after: Annotated[Optional[int], Query(ge=0)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> dict:
    try:
        messages = store.list_messages(room, after=after, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"room": normalize_room(room), "messages": [msg.to_dict() for msg in messages]}


@app.get("/rooms/{room}/verify")
def verify_room(room: str, store: Annotated[MessageStore, Depends(store_dep)]) -> dict:
    try:
        return store.verify_room(room)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.websocket("/rooms/{room}/ws")
async def room_socket(room: str, websocket: WebSocket) -> None:
    try:
        normalized_room = normalize_room(room)
    except ValueError:
        await websocket.close(code=1008)
        return
    await app.state.connections.connect(normalized_room, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        app.state.connections.disconnect(normalized_room, websocket)
