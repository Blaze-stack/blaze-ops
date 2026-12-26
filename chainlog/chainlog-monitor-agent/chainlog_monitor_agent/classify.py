from __future__ import annotations

from typing import Optional, Tuple

from .models import HttpMonitor, MonitorConfig, MonitorResult, ProbeObservation, TcpMonitor


def classify_result(monitor: MonitorConfig, observation: ProbeObservation) -> MonitorResult:
    if isinstance(monitor, HttpMonitor):
        return _classify_http(monitor, observation)
    if isinstance(monitor, TcpMonitor):
        return _classify_tcp(monitor, observation)
    raise TypeError("Unsupported monitor type")


def _classify_http(monitor: HttpMonitor, observation: ProbeObservation) -> MonitorResult:
    if observation.error_type:
        message = "Monitor %s is down: %s" % (monitor.name, observation.error_type)
        return MonitorResult(
            monitor=monitor.name,
            probe="http",
            target=monitor.safe_target,
            checked_at=observation.checked_at,
            status="down",
            severity="error",
            ok=False,
            message=message,
            latency_ms=observation.latency_ms,
            expected_statuses=list(monitor.expected_statuses),
            error_type=observation.error_type,
        )

    content_ok, content_reason = _content_result(monitor, observation.body_text or "")
    latency_status, latency_reason = _latency_status(monitor, observation.latency_ms)

    if observation.status_code not in monitor.expected_statuses:
        status = "degraded"
        severity = "warning"
        ok = False
        reason = "HTTP status %s not in %s" % (observation.status_code, monitor.expected_statuses)
    elif not content_ok:
        status = "degraded"
        severity = "warning"
        ok = False
        reason = content_reason or "content check failed"
    elif latency_status:
        status = "degraded"
        severity = "warning"
        ok = False
        reason = latency_reason or "latency threshold exceeded"
    else:
        status = "up"
        severity = "info"
        ok = True
        reason = ""

    message = "Monitor %s is %s" % (monitor.name, status)
    if reason:
        message = "%s: %s" % (message, reason)
    return MonitorResult(
        monitor=monitor.name,
        probe="http",
        target=monitor.safe_target,
        checked_at=observation.checked_at,
        status=status,
        severity=severity,
        ok=ok,
        message=message,
        latency_ms=observation.latency_ms,
        status_code=observation.status_code,
        expected_statuses=list(monitor.expected_statuses),
        content_ok=content_ok,
    )


def _classify_tcp(monitor: TcpMonitor, observation: ProbeObservation) -> MonitorResult:
    if observation.error_type:
        message = "Monitor %s is down: %s" % (monitor.name, observation.error_type)
        return MonitorResult(
            monitor=monitor.name,
            probe="tcp",
            target=monitor.safe_target,
            checked_at=observation.checked_at,
            status="down",
            severity="error",
            ok=False,
            message=message,
            latency_ms=observation.latency_ms,
            error_type=observation.error_type,
        )

    latency_status, latency_reason = _latency_status(monitor, observation.latency_ms)
    if latency_status:
        status = "degraded"
        severity = "warning"
        ok = False
        reason = latency_reason or "latency threshold exceeded"
    else:
        status = "up"
        severity = "info"
        ok = True
        reason = ""

    message = "Monitor %s is %s" % (monitor.name, status)
    if reason:
        message = "%s: %s" % (message, reason)
    return MonitorResult(
        monitor=monitor.name,
        probe="tcp",
        target=monitor.safe_target,
        checked_at=observation.checked_at,
        status=status,
        severity=severity,
        ok=ok,
        message=message,
        latency_ms=observation.latency_ms,
    )


def _content_result(monitor: HttpMonitor, body: str) -> Tuple[bool, Optional[str]]:
    if monitor.expect_text is not None and monitor.expect_text not in body:
        return False, "expected content was not present"
    if monitor.reject_text is not None and monitor.reject_text in body:
        return False, "rejected content was present"
    return True, None


def _latency_status(monitor: MonitorConfig, latency_ms: Optional[float]) -> Tuple[bool, Optional[str]]:
    if latency_ms is None:
        return False, None
    if monitor.latency_fail_ms is not None and latency_ms > monitor.latency_fail_ms:
        return True, "latency %.2fms exceeded fail threshold %.2fms" % (latency_ms, monitor.latency_fail_ms)
    if monitor.latency_warn_ms is not None and latency_ms > monitor.latency_warn_ms:
        return True, "latency %.2fms exceeded warn threshold %.2fms" % (latency_ms, monitor.latency_warn_ms)
    return False, None
