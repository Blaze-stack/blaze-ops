from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union
from urllib.parse import urlsplit, urlunsplit


STATE_RANK = {"up": 0, "degraded": 1, "down": 2}


@dataclass(frozen=True)
class Settings:
    interval_seconds: float = 60.0
    timeout_seconds: float = 5.0
    history_file: str = ".chainlog-monitor-history.jsonl"
    history_max_bytes: int = 5 * 1024 * 1024
    user_agent: str = "chainlog-monitor-agent/0.1"


@dataclass(frozen=True)
class HttpMonitor:
    name: str
    url: str
    method: str = "GET"
    expected_statuses: List[int] = field(default_factory=lambda: [200])
    expect_text: Optional[str] = None
    reject_text: Optional[str] = None
    headers: Dict[str, str] = field(default_factory=dict)
    timeout_seconds: float = 5.0
    latency_warn_ms: Optional[float] = None
    latency_fail_ms: Optional[float] = None
    public_target: Optional[str] = None
    max_body_bytes: int = 65536
    type: str = "http"

    @property
    def safe_target(self) -> str:
        return self.public_target or sanitize_url(self.url)


@dataclass(frozen=True)
class TcpMonitor:
    name: str
    host: str
    port: int
    timeout_seconds: float = 5.0
    latency_warn_ms: Optional[float] = None
    latency_fail_ms: Optional[float] = None
    public_target: Optional[str] = None
    type: str = "tcp"

    @property
    def safe_target(self) -> str:
        return self.public_target or "%s:%s" % (self.host, self.port)


MonitorConfig = Union[HttpMonitor, TcpMonitor]


@dataclass(frozen=True)
class OutputConfig:
    type: str
    enabled: bool = True
    send: str = "failures"
    url: Optional[str] = None
    webhook_url: Optional[str] = None
    token: Optional[str] = None
    username: str = "Chainlog Monitor Agent"
    timeout_seconds: float = 10.0


@dataclass(frozen=True)
class AppConfig:
    settings: Settings
    monitors: List[MonitorConfig]
    outputs: List[OutputConfig]


@dataclass(frozen=True)
class ProbeObservation:
    monitor_name: str
    probe: str
    target: str
    checked_at: str
    latency_ms: Optional[float]
    status_code: Optional[int] = None
    expected_statuses: List[int] = field(default_factory=list)
    body_text: Optional[str] = field(default=None, repr=False)
    error_type: Optional[str] = None
    error_message: Optional[str] = None


@dataclass(frozen=True)
class MonitorResult:
    monitor: str
    probe: str
    target: str
    checked_at: str
    status: str
    severity: str
    ok: bool
    message: str
    latency_ms: Optional[float] = None
    status_code: Optional[int] = None
    expected_statuses: List[int] = field(default_factory=list)
    content_ok: Optional[bool] = None
    error_type: Optional[str] = None

    def history_record(self) -> Dict[str, Any]:
        record: Dict[str, Any] = {
            "checked_at": self.checked_at,
            "monitor": self.monitor,
            "probe": self.probe,
            "status": self.status,
            "severity": self.severity,
            "ok": self.ok,
            "target": self.target,
            "latency_ms": self.latency_ms,
            "message": self.message,
        }
        if self.status_code is not None:
            record["status_code"] = self.status_code
        if self.expected_statuses:
            record["expected_statuses"] = list(self.expected_statuses)
        if self.content_ok is not None:
            record["content_ok"] = self.content_ok
        if self.error_type:
            record["error_type"] = self.error_type
        return record

    def to_event(self) -> Dict[str, Any]:
        raw: Dict[str, Any] = {}
        if self.status_code is not None:
            raw["status_code"] = self.status_code
        if self.expected_statuses:
            raw["expected_statuses"] = list(self.expected_statuses)
        if self.content_ok is not None:
            raw["content_ok"] = self.content_ok
        if self.error_type:
            raw["error_type"] = self.error_type

        event: Dict[str, Any] = {
            "source": "chainlog-monitor-agent",
            "kind": "monitor.check",
            "version": "1",
            "timestamp": self.checked_at,
            "severity": self.severity,
            "message": self.message,
            "monitor": self.monitor,
            "status": self.status,
            "probe": self.probe,
            "target": self.target,
            "latency_ms": self.latency_ms,
            "raw": raw,
        }
        if self.probe == "http":
            event["url"] = self.target
        return event


def sanitize_url(url: str) -> str:
    """Return a public-safe URL without userinfo, query, or fragment."""

    parsed = urlsplit(url)
    host = parsed.hostname or ""
    if ":" in host and not host.startswith("["):
        host = "[%s]" % host
    netloc = host
    if parsed.port is not None:
        netloc = "%s:%s" % (netloc, parsed.port)
    path = parsed.path or "/"
    return urlunsplit((parsed.scheme, netloc, path, "", ""))


def state_allows(send: str, status: str) -> bool:
    if send == "all":
        return True
    if send == "failures":
        return status != "up"
    raise ValueError("Unsupported send policy: %s" % send)
