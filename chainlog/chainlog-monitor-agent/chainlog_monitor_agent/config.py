from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from .models import AppConfig, HttpMonitor, MonitorConfig, OutputConfig, Settings, TcpMonitor


class ConfigError(ValueError):
    pass


_HOST_RANGE_PATTERN = re.compile(r"[*\[\],/]|\.\.|--")
_IP_RANGE_PATTERN = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}-\d{1,3}(?:\.\d{1,3}){3}$")
_REDACTED_PATTERN = re.compile(r"(REDACTED|YOUR_|CHANGE_ME|TOKEN_HERE)", re.IGNORECASE)


def load_config(path: str) -> AppConfig:
    config_path = Path(path)
    if not config_path.exists():
        raise ConfigError("Config file not found: %s" % config_path)
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError("Config must be valid JSON: %s" % exc) from exc
    return parse_config(raw, base_dir=config_path.parent)


def parse_config(raw: Dict[str, Any], base_dir: Optional[Path] = None) -> AppConfig:
    if not isinstance(raw, dict):
        raise ConfigError("Config root must be an object")

    settings = _parse_settings(raw.get("settings", {}), base_dir=base_dir)
    monitors_raw = raw.get("monitors")
    if not isinstance(monitors_raw, list) or not monitors_raw:
        raise ConfigError("Config requires a non-empty monitors list")
    monitors = [_parse_monitor(item, index, settings) for index, item in enumerate(monitors_raw)]

    outputs_raw = raw.get("outputs", [{"type": "console", "send": "all"}])
    if not isinstance(outputs_raw, list):
        raise ConfigError("outputs must be a list")
    outputs = [_parse_output(item, index, settings) for index, item in enumerate(outputs_raw)]

    return AppConfig(settings=settings, monitors=monitors, outputs=outputs)


def _parse_settings(raw: Any, base_dir: Optional[Path]) -> Settings:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ConfigError("settings must be an object")
    interval = _number(raw.get("interval_seconds", 60), "settings.interval_seconds", minimum=1)
    timeout = _number(raw.get("timeout_seconds", 5), "settings.timeout_seconds", minimum=0.1)
    history_file = str(raw.get("history_file", ".chainlog-monitor-history.jsonl"))
    if not history_file:
        raise ConfigError("settings.history_file must not be empty")
    if base_dir and not Path(history_file).is_absolute():
        history_file = str(base_dir / history_file)
    history_max_bytes = int(_number(raw.get("history_max_bytes", 5 * 1024 * 1024), "settings.history_max_bytes", minimum=1024))
    user_agent = str(raw.get("user_agent", "chainlog-monitor-agent/0.1")).strip()
    if not user_agent:
        raise ConfigError("settings.user_agent must not be empty")
    return Settings(
        interval_seconds=interval,
        timeout_seconds=timeout,
        history_file=history_file,
        history_max_bytes=history_max_bytes,
        user_agent=user_agent,
    )


def _parse_monitor(raw: Any, index: int, settings: Settings) -> MonitorConfig:
    if not isinstance(raw, dict):
        raise ConfigError("monitors[%s] must be an object" % index)
    name = str(raw.get("name", "")).strip()
    if not name:
        raise ConfigError("monitors[%s].name is required" % index)
    monitor_type = str(raw.get("type", "http")).lower().strip()
    timeout = _number(raw.get("timeout_seconds", settings.timeout_seconds), "monitors[%s].timeout_seconds" % index, minimum=0.1)
    latency_warn = _optional_number(raw.get("latency_warn_ms"), "monitors[%s].latency_warn_ms" % index, minimum=0)
    latency_fail = _optional_number(raw.get("latency_fail_ms"), "monitors[%s].latency_fail_ms" % index, minimum=0)
    if latency_warn is not None and latency_fail is not None and latency_fail < latency_warn:
        raise ConfigError("monitors[%s].latency_fail_ms must be >= latency_warn_ms" % index)
    public_target = _optional_string(raw.get("public_target"))

    if monitor_type == "http":
        return _parse_http_monitor(raw, index, name, timeout, latency_warn, latency_fail, public_target, settings)
    if monitor_type == "tcp":
        return _parse_tcp_monitor(raw, index, name, timeout, latency_warn, latency_fail, public_target)
    raise ConfigError("monitors[%s].type must be http or tcp" % index)


def _parse_http_monitor(
    raw: Dict[str, Any],
    index: int,
    name: str,
    timeout: float,
    latency_warn: Optional[float],
    latency_fail: Optional[float],
    public_target: Optional[str],
    settings: Settings,
) -> HttpMonitor:
    url = str(raw.get("url", "")).strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ConfigError("monitors[%s].url must be http(s)" % index)
    if parsed.hostname and _looks_like_range_host(parsed.hostname):
        raise ConfigError("monitors[%s].url host must be one explicit host, not a range or CIDR" % index)

    method = str(raw.get("method", "GET")).upper().strip()
    if method not in {"GET", "HEAD"}:
        raise ConfigError("monitors[%s].method must be GET or HEAD" % index)

    expected = raw.get("expected_statuses", raw.get("expected_status", [200]))
    expected_statuses = _parse_statuses(expected, "monitors[%s].expected_statuses" % index)
    expect_text = _optional_string(raw.get("expect_text"))
    reject_text = _optional_string(raw.get("reject_text"))
    if method == "HEAD" and (expect_text or reject_text):
        raise ConfigError("monitors[%s] cannot use content checks with HEAD" % index)

    headers_raw = raw.get("headers", {})
    if not isinstance(headers_raw, dict):
        raise ConfigError("monitors[%s].headers must be an object" % index)
    headers = {str(key): str(value) for key, value in headers_raw.items()}
    headers.setdefault("User-Agent", settings.user_agent)

    max_body_bytes = int(_number(raw.get("max_body_bytes", 65536), "monitors[%s].max_body_bytes" % index, minimum=128))
    return HttpMonitor(
        name=name,
        url=url,
        method=method,
        expected_statuses=expected_statuses,
        expect_text=expect_text,
        reject_text=reject_text,
        headers=headers,
        timeout_seconds=timeout,
        latency_warn_ms=latency_warn,
        latency_fail_ms=latency_fail,
        public_target=public_target,
        max_body_bytes=max_body_bytes,
    )


def _parse_tcp_monitor(
    raw: Dict[str, Any],
    index: int,
    name: str,
    timeout: float,
    latency_warn: Optional[float],
    latency_fail: Optional[float],
    public_target: Optional[str],
) -> TcpMonitor:
    host = str(raw.get("host", "")).strip()
    if not host:
        raise ConfigError("monitors[%s].host is required" % index)
    if _looks_like_range_host(host):
        raise ConfigError("monitors[%s].host must be one explicit host, not a range or CIDR" % index)
    if "ports" in raw:
        raise ConfigError("monitors[%s] must use one explicit port, not ports" % index)
    port = int(_number(raw.get("port"), "monitors[%s].port" % index, minimum=1, maximum=65535))
    return TcpMonitor(
        name=name,
        host=host,
        port=port,
        timeout_seconds=timeout,
        latency_warn_ms=latency_warn,
        latency_fail_ms=latency_fail,
        public_target=public_target,
    )


def _parse_output(raw: Any, index: int, settings: Settings) -> OutputConfig:
    if not isinstance(raw, dict):
        raise ConfigError("outputs[%s] must be an object" % index)
    output_type = str(raw.get("type", "")).lower().strip()
    if output_type not in {"console", "chainlog", "discord"}:
        raise ConfigError("outputs[%s].type must be console, chainlog, or discord" % index)
    enabled = bool(raw.get("enabled", True))
    send = str(raw.get("send", "all" if output_type == "console" else "failures")).lower().strip()
    if send not in {"all", "failures"}:
        raise ConfigError("outputs[%s].send must be all or failures" % index)
    timeout = _number(raw.get("timeout_seconds", settings.timeout_seconds), "outputs[%s].timeout_seconds" % index, minimum=0.1)

    url = _resolve_value(raw, "url", "url_env")
    webhook_url = _resolve_value(raw, "webhook_url", "webhook_url_env")
    token = _resolve_value(raw, "token", "token_env")

    if enabled and output_type == "chainlog":
        _require_http_url(url, "outputs[%s].url" % index)
        _reject_redacted(token, "outputs[%s].token" % index)
    if enabled and output_type == "discord":
        _require_http_url(webhook_url, "outputs[%s].webhook_url" % index)
        _reject_redacted(webhook_url, "outputs[%s].webhook_url" % index)

    username = str(raw.get("username", "Chainlog Monitor Agent"))
    return OutputConfig(
        type=output_type,
        enabled=enabled,
        send=send,
        url=url,
        webhook_url=webhook_url,
        token=token,
        username=username,
        timeout_seconds=timeout,
    )


def _resolve_value(raw: Dict[str, Any], direct_key: str, env_key: str) -> Optional[str]:
    if env_key in raw:
        env_name = str(raw.get(env_key, "")).strip()
        if not env_name:
            return None
        return os.environ.get(env_name)
    if direct_key not in raw:
        return None
    value = raw.get(direct_key)
    if value is None:
        return None
    return str(value)


def _parse_statuses(raw: Any, label: str) -> List[int]:
    if isinstance(raw, int):
        values = [raw]
    elif isinstance(raw, list):
        values = raw
    else:
        raise ConfigError("%s must be an int or list of ints" % label)
    statuses: List[int] = []
    for value in values:
        if not isinstance(value, int):
            raise ConfigError("%s must contain only ints" % label)
        if value < 100 or value > 599:
            raise ConfigError("%s must contain HTTP status codes from 100 to 599" % label)
        statuses.append(value)
    if not statuses:
        raise ConfigError("%s must not be empty" % label)
    return sorted(set(statuses))


def _looks_like_range_host(host: str) -> bool:
    return bool(_HOST_RANGE_PATTERN.search(host) or _IP_RANGE_PATTERN.search(host))


def _number(raw: Any, label: str, minimum: Optional[float] = None, maximum: Optional[float] = None) -> float:
    if raw is None:
        raise ConfigError("%s is required" % label)
    if not isinstance(raw, (int, float)):
        raise ConfigError("%s must be a number" % label)
    value = float(raw)
    if minimum is not None and value < minimum:
        raise ConfigError("%s must be >= %s" % (label, minimum))
    if maximum is not None and value > maximum:
        raise ConfigError("%s must be <= %s" % (label, maximum))
    return value


def _optional_number(raw: Any, label: str, minimum: Optional[float] = None) -> Optional[float]:
    if raw is None:
        return None
    return _number(raw, label, minimum=minimum)


def _optional_string(raw: Any) -> Optional[str]:
    if raw is None:
        return None
    value = str(raw)
    return value if value else None


def _require_http_url(url: Optional[str], label: str) -> None:
    if not url:
        raise ConfigError("%s is required when output is enabled" % label)
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ConfigError("%s must be http(s)" % label)


def _reject_redacted(value: Optional[str], label: str) -> None:
    if value and _REDACTED_PATTERN.search(value):
        raise ConfigError("%s looks like a redacted placeholder" % label)


def summarize_config(config: AppConfig) -> str:
    enabled_outputs = [output.type for output in config.outputs if output.enabled]
    return "monitors=%s outputs=%s interval_seconds=%s history_file=%s" % (
        len(config.monitors),
        ",".join(enabled_outputs) if enabled_outputs else "none",
        int(config.settings.interval_seconds),
        config.settings.history_file,
    )
