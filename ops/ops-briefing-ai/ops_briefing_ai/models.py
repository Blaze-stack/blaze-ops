from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    chainlog = "chainlog"
    public_ops_status = "public_ops_status"
    edgepower = "edgepower"
    local = "local"


class EventSeverity(str, Enum):
    critical = "critical"
    error = "error"
    warning = "warning"
    info = "info"
    success = "success"
    unknown = "unknown"


class EventCategory(str, Enum):
    incident = "incident"
    change = "change"
    failed_job = "failed_job"
    unhealthy_monitor = "unhealthy_monitor"
    action = "action"
    other = "other"


class NormalizedEvent(BaseModel):
    source: SourceType
    category: EventCategory = EventCategory.other
    severity: EventSeverity = EventSeverity.unknown
    title: str
    details: Optional[str] = None
    service: Optional[str] = None
    status: Optional[str] = None
    timestamp: Optional[datetime] = None
    raw: dict[str, Any] = Field(default_factory=dict)


class BriefingInput(BaseModel):
    events: list[dict[str, Any]] = Field(default_factory=list)
    source: Optional[SourceType] = None
    title: str = "Ops Briefing"
    use_llm: bool = False
    post_chainlog: bool = False
    send_discord: bool = False


class BriefingRequest(BaseModel):
    chainlog_events_url: Optional[str] = None
    public_ops_status_url: Optional[str] = None
    edgepower_events_url: Optional[str] = None
    files: list[str] = Field(default_factory=list)
    inline_events: list[dict[str, Any]] = Field(default_factory=list)
    title: str = "Ops Briefing"
    output_format: Literal["markdown", "json"] = "markdown"
    use_llm: bool = False
    post_chainlog: bool = False
    send_discord: bool = False


class Briefing(BaseModel):
    title: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    summary: str
    incidents: list[NormalizedEvent] = Field(default_factory=list)
    changes: list[NormalizedEvent] = Field(default_factory=list)
    failed_jobs: list[NormalizedEvent] = Field(default_factory=list)
    unhealthy_monitors: list[NormalizedEvent] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
    source_counts: dict[str, int] = Field(default_factory=dict)
    llm_used: bool = False
