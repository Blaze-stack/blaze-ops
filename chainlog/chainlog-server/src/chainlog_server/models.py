from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class EventCreate(BaseModel):
    kind: str = Field(..., min_length=1, max_length=128)
    message: str = Field(..., min_length=1, max_length=4000)
    actor: Optional[str] = Field(default=None, max_length=256)
    metadata: dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(extra="forbid")


class EventRecord(BaseModel):
    sequence: int
    timestamp: str
    kind: str
    message: str
    actor: Optional[str]
    metadata: dict[str, Any]
    previous_hash: Optional[str]
    hash: str


class EventsResponse(BaseModel):
    count: int
    events: List[EventRecord]


class HealthResponse(BaseModel):
    status: str
    storage: str
    database: str


class VerifyResponse(BaseModel):
    ok: bool
    event_count: int
    broken_sequence: Optional[int] = None
    reason: Optional[str] = None
    head_hash: Optional[str] = None
