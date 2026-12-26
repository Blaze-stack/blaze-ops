from __future__ import annotations

import socket
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Optional

from .classify import classify_result
from .models import HttpMonitor, MonitorConfig, MonitorResult, ProbeObservation, TcpMonitor


def run_probe(monitor: MonitorConfig) -> MonitorResult:
    if isinstance(monitor, HttpMonitor):
        observation = probe_http(monitor)
    elif isinstance(monitor, TcpMonitor):
        observation = probe_tcp(monitor)
    else:
        raise TypeError("Unsupported monitor type")
    return classify_result(monitor, observation)


def probe_http(monitor: HttpMonitor) -> ProbeObservation:
    checked_at = _utc_now()
    start = time.perf_counter()
    request = urllib.request.Request(monitor.url, headers=monitor.headers, method=monitor.method)
    status_code: Optional[int] = None
    body_text: Optional[str] = None

    try:
        with urllib.request.urlopen(request, timeout=monitor.timeout_seconds) as response:
            status_code = int(getattr(response, "status", response.getcode()))
            if monitor.method != "HEAD":
                body_text = _read_text(response, monitor.max_body_bytes)
        latency_ms = _elapsed_ms(start)
        return ProbeObservation(
            monitor_name=monitor.name,
            probe="http",
            target=monitor.safe_target,
            checked_at=checked_at,
            latency_ms=latency_ms,
            status_code=status_code,
            expected_statuses=list(monitor.expected_statuses),
            body_text=body_text,
        )
    except urllib.error.HTTPError as exc:
        status_code = int(exc.code)
        if monitor.method != "HEAD":
            body_text = _read_text(exc, monitor.max_body_bytes)
        return ProbeObservation(
            monitor_name=monitor.name,
            probe="http",
            target=monitor.safe_target,
            checked_at=checked_at,
            latency_ms=_elapsed_ms(start),
            status_code=status_code,
            expected_statuses=list(monitor.expected_statuses),
            body_text=body_text,
        )
    except socket.timeout:
        return _error_observation(monitor.name, "http", monitor.safe_target, checked_at, start, "TimeoutError")
    except urllib.error.URLError as exc:
        error_type = _url_error_type(exc)
        return _error_observation(monitor.name, "http", monitor.safe_target, checked_at, start, error_type)
    except OSError as exc:
        return _error_observation(monitor.name, "http", monitor.safe_target, checked_at, start, exc.__class__.__name__)


def probe_tcp(monitor: TcpMonitor) -> ProbeObservation:
    checked_at = _utc_now()
    start = time.perf_counter()
    try:
        with socket.create_connection((monitor.host, monitor.port), timeout=monitor.timeout_seconds):
            pass
        return ProbeObservation(
            monitor_name=monitor.name,
            probe="tcp",
            target=monitor.safe_target,
            checked_at=checked_at,
            latency_ms=_elapsed_ms(start),
        )
    except socket.timeout:
        return _error_observation(monitor.name, "tcp", monitor.safe_target, checked_at, start, "TimeoutError")
    except OSError as exc:
        return _error_observation(monitor.name, "tcp", monitor.safe_target, checked_at, start, exc.__class__.__name__)


def _read_text(response, max_body_bytes: int) -> str:
    data = response.read(max_body_bytes)
    content_type = response.headers.get("Content-Type", "") if hasattr(response, "headers") else ""
    charset = "utf-8"
    if "charset=" in content_type:
        charset = content_type.split("charset=", 1)[1].split(";", 1)[0].strip() or "utf-8"
    return data.decode(charset, errors="replace")


def _url_error_type(exc: urllib.error.URLError) -> str:
    reason = getattr(exc, "reason", None)
    if reason is None:
        return exc.__class__.__name__
    return reason.__class__.__name__


def _error_observation(
    monitor_name: str,
    probe: str,
    target: str,
    checked_at: str,
    start: float,
    error_type: str,
) -> ProbeObservation:
    return ProbeObservation(
        monitor_name=monitor_name,
        probe=probe,
        target=target,
        checked_at=checked_at,
        latency_ms=_elapsed_ms(start),
        error_type=error_type,
    )


def _elapsed_ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 2)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
