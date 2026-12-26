from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """Raised when a capacity oracle config is invalid."""


DEFAULT_WEIGHTS: dict[str, float] = {
    "availability": 0.24,
    "cpu": 0.18,
    "memory": 0.16,
    "gpu": 0.14,
    "price": 0.12,
    "reliability": 0.08,
    "freshness": 0.06,
    "network": 0.02,
}


@dataclass
class SourceConfig:
    name: str
    type: str
    path: str | None = None
    url: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    timeout_seconds: float = 10.0


@dataclass
class ScoringConfig:
    stale_after_seconds: int = 300
    overload_load_threshold: float = 0.9
    min_available_ratio: float = 0.12
    weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))


@dataclass
class PublicEventConfig:
    node_id_mode: str = "hash"
    node_id_salt: str = ""
    top_n: int = 20


@dataclass
class OutputConfig:
    type: str
    enabled: bool = True
    path: str | None = None
    url: str | None = None
    token: str | None = None
    webhook_url: str | None = None
    timeout_seconds: float = 10.0
    pretty: bool = False


@dataclass
class OracleConfig:
    sources: list[SourceConfig]
    scoring: ScoringConfig = field(default_factory=ScoringConfig)
    outputs: list[OutputConfig] = field(default_factory=list)
    store_path: str = "edgepower-capacity.sqlite3"
    poll_interval_seconds: int = 60
    public_event: PublicEventConfig = field(default_factory=PublicEventConfig)
    base_dir: Path = field(default_factory=lambda: Path.cwd())


SECRET_KEYS = {"authorization", "token", "webhook_url", "secret", "api_key", "password"}


def load_config(path: str | os.PathLike[str]) -> OracleConfig:
    config_path = Path(path).expanduser().resolve()
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"config file not found: {config_path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"config file is not valid JSON: line {exc.lineno}") from exc
    expanded = _expand_env(raw)
    return parse_config(expanded, base_dir=config_path.parent)


def parse_config(raw: dict[str, Any], base_dir: Path | None = None) -> OracleConfig:
    base_dir = (base_dir or Path.cwd()).resolve()
    source_items = [item for item in raw.get("sources", []) if bool(item.get("enabled", True))]
    sources = [_parse_source(item, base_dir) for item in source_items]
    if not sources:
        raise ConfigError("config must define at least one source")

    scoring_raw = raw.get("scoring", {})
    weights = dict(DEFAULT_WEIGHTS)
    weights.update({str(k): float(v) for k, v in scoring_raw.get("weights", {}).items()})
    _validate_weights(weights)
    scoring = ScoringConfig(
        stale_after_seconds=int(scoring_raw.get("stale_after_seconds", 300)),
        overload_load_threshold=float(scoring_raw.get("overload_load_threshold", 0.9)),
        min_available_ratio=float(scoring_raw.get("min_available_ratio", 0.12)),
        weights=weights,
    )

    event_raw = raw.get("public_event", {})
    public_event = PublicEventConfig(
        node_id_mode=str(event_raw.get("node_id_mode", "hash")),
        node_id_salt=str(event_raw.get("node_id_salt", "")),
        top_n=int(event_raw.get("top_n", 20)),
    )
    if public_event.node_id_mode not in {"hash", "plain"}:
        raise ConfigError("public_event.node_id_mode must be 'hash' or 'plain'")

    outputs = [_parse_output(item, base_dir) for item in raw.get("outputs", [])]
    store_path = _resolve_path(str(raw.get("store_path", "edgepower-capacity.sqlite3")), base_dir)
    return OracleConfig(
        sources=sources,
        scoring=scoring,
        outputs=outputs,
        store_path=store_path,
        poll_interval_seconds=int(raw.get("poll_interval_seconds", 60)),
        public_event=public_event,
        base_dir=base_dir,
    )


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            if any(secret in key.lower() for secret in SECRET_KEYS):
                redacted[key] = "***REDACTED***"
            else:
                redacted[key] = redact(item)
        return redacted
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def _parse_source(raw: dict[str, Any], base_dir: Path) -> SourceConfig:
    source_type = str(raw.get("type", "")).lower()
    name = str(raw.get("name") or source_type or "source")
    if source_type in {"local", "local_json", "file"}:
        path = raw.get("path")
        if not path:
            raise ConfigError(f"local_json source '{name}' requires path")
        return SourceConfig(
            name=name,
            type="local_json",
            path=_resolve_path(str(path), base_dir),
            timeout_seconds=float(raw.get("timeout_seconds", 10)),
        )
    if source_type == "http":
        url = raw.get("url")
        if not url:
            raise ConfigError(f"http source '{name}' requires url")
        headers = {str(k): str(v) for k, v in raw.get("headers", {}).items()}
        return SourceConfig(
            name=name,
            type="http",
            url=str(url),
            headers=headers,
            timeout_seconds=float(raw.get("timeout_seconds", 10)),
        )
    raise ConfigError(f"unsupported source type for '{name}': {source_type}")


def _parse_output(raw: dict[str, Any], base_dir: Path) -> OutputConfig:
    output_type = str(raw.get("type", "")).lower()
    if output_type not in {"json", "chainlog", "discord"}:
        raise ConfigError(f"unsupported output type: {output_type}")
    path = raw.get("path")
    return OutputConfig(
        type=output_type,
        enabled=bool(raw.get("enabled", True)),
        path=_resolve_path(str(path), base_dir) if path else None,
        url=str(raw["url"]) if raw.get("url") else None,
        token=str(raw["token"]) if raw.get("token") else None,
        webhook_url=str(raw["webhook_url"]) if raw.get("webhook_url") else None,
        timeout_seconds=float(raw.get("timeout_seconds", 10)),
        pretty=bool(raw.get("pretty", False)),
    )


def _resolve_path(path: str, base_dir: Path) -> str:
    candidate = Path(path).expanduser()
    if candidate.is_absolute():
        return str(candidate)
    return str((base_dir / candidate).resolve())


def _expand_env(value: Any) -> Any:
    if isinstance(value, str):
        return os.path.expandvars(value)
    if isinstance(value, list):
        return [_expand_env(item) for item in value]
    if isinstance(value, dict):
        return {key: _expand_env(item) for key, item in value.items()}
    return value


def _validate_weights(weights: dict[str, float]) -> None:
    if not weights:
        raise ConfigError("scoring.weights cannot be empty")
    for key, value in weights.items():
        if value < 0:
            raise ConfigError(f"scoring weight '{key}' cannot be negative")
    total = sum(weights.values())
    if total <= 0:
        raise ConfigError("sum of scoring weights must be positive")
