"""JSON configuration support."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import ArchiverError


@dataclass(frozen=True)
class ArchiveConfig:
    """Runtime configuration loaded from JSON and CLI flags."""

    archive_dir: str | None = None
    source_file: str | None = None
    feed_url: str | None = None
    hmac_secret_env: str | None = None
    signing_key_id: str | None = None
    publish_url: str | None = None
    publish_jsonl: str | None = None
    retention_keep_last: int | None = None
    retention_max_age_days: int | None = None
    request_timeout_seconds: float = 30.0

    @classmethod
    def from_mapping(cls, payload: dict[str, Any]) -> "ArchiveConfig":
        source = payload.get("source") if isinstance(payload.get("source"), dict) else {}
        signing = payload.get("signing") if isinstance(payload.get("signing"), dict) else {}
        outputs = payload.get("outputs") if isinstance(payload.get("outputs"), dict) else {}
        retention = payload.get("retention") if isinstance(payload.get("retention"), dict) else {}
        return cls(
            archive_dir=payload.get("archive_dir"),
            source_file=_first_present(source, "file", payload, "source_file"),
            feed_url=_first_present(source, "feed_url", payload, "feed_url"),
            hmac_secret_env=_first_present(signing, "hmac_secret_env", payload, "hmac_secret_env"),
            signing_key_id=_first_present(signing, "key_id", payload, "signing_key_id"),
            publish_url=_first_present(outputs, "chainlog_url", payload, "publish_url"),
            publish_jsonl=_first_present(outputs, "jsonl", payload, "publish_jsonl"),
            retention_keep_last=_first_present(retention, "keep_last", payload, "retention_keep_last"),
            retention_max_age_days=_first_present(retention, "max_age_days", payload, "retention_max_age_days"),
            request_timeout_seconds=float(payload.get("request_timeout_seconds", 30.0)),
        )


def _first_present(primary: dict[str, Any], primary_key: str, fallback: dict[str, Any], fallback_key: str) -> Any:
    if primary_key in primary:
        return primary[primary_key]
    return fallback.get(fallback_key)


def load_config(path: str | Path | None) -> ArchiveConfig:
    """Load JSON config if a path is provided, otherwise return defaults."""

    if path is None:
        return ArchiveConfig()
    config_path = Path(path)
    try:
        payload = json.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ArchiverError(f"config file does not exist: {config_path}") from exc
    except json.JSONDecodeError as exc:
        raise ArchiverError(f"config file is not valid JSON: {config_path}") from exc
    if not isinstance(payload, dict):
        raise ArchiverError("config file must contain a JSON object")
    return ArchiveConfig.from_mapping(payload)


def value_from_cli(cli_value: Any, config_value: Any) -> Any:
    """Prefer CLI values while allowing config defaults."""

    return config_value if cli_value is None else cli_value
