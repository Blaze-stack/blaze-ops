from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any, Mapping
from urllib.parse import urlparse


class ConfigError(ValueError):
    """Raised when a bridge configuration is invalid."""


DIRECTIONS = {"mesh_to_chainlog", "chainlog_to_mesh", "both", "off"}
FORBIDDEN_SECRET_KEYS = {
    "token",
    "api_token",
    "api_key",
    "apikey",
    "authorization",
    "password",
    "secret",
    "webhook_url",
}


@dataclass(frozen=True)
class MeshRoomConfig:
    id: str
    name: str | None = None
    direction: str = "mesh_to_chainlog"
    publish_to_chainlog: bool = True
    publish_to_jsonl: bool = True
    publish_to_discord: bool = False

    @property
    def mesh_to_chainlog_enabled(self) -> bool:
        return self.direction in {"mesh_to_chainlog", "both"}

    @property
    def chainlog_to_mesh_enabled(self) -> bool:
        return self.direction in {"chainlog_to_mesh", "both"}

    @property
    def label(self) -> str:
        return self.name or self.id


@dataclass(frozen=True)
class MeshConfig:
    base_url: str
    token_env: str | None
    rooms: tuple[MeshRoomConfig, ...]
    timeout_seconds: float = 10.0
    signature_secret_env: str | None = None


@dataclass(frozen=True)
class ChainlogConfig:
    enabled: bool
    base_url: str
    token_env: str | None
    ingest_path: str = "/events"
    poll_path: str = "/events"
    source: str = "mesh-room-bridge"
    timeout_seconds: float = 10.0


@dataclass(frozen=True)
class DiscordConfig:
    enabled: bool = False
    webhook_url_env: str | None = None
    timeout_seconds: float = 10.0


@dataclass(frozen=True)
class OutputConfig:
    sqlite_path: Path
    jsonl_path: Path
    write_jsonl: bool = True
    publish_chainlog: bool = True
    publish_discord: bool = False


@dataclass(frozen=True)
class PollConfig:
    interval_seconds: float = 30.0
    since_minutes: float = 15.0
    page_size: int = 100
    max_iterations: int | None = None


@dataclass(frozen=True)
class RedactionPatternConfig:
    name: str
    pattern: str
    replacement: str = "[REDACTED]"


@dataclass(frozen=True)
class RedactionConfig:
    patterns: tuple[RedactionPatternConfig, ...]
    max_message_chars: int = 2000


@dataclass(frozen=True)
class ChainlogToMeshConfig:
    enabled: bool = False
    room_id: str | None = None
    event_types: tuple[str, ...] = ()
    prefix: str = "Chainlog"


@dataclass(frozen=True)
class AppConfig:
    config_path: Path
    mesh: MeshConfig
    chainlog: ChainlogConfig
    discord: DiscordConfig
    outputs: OutputConfig
    poll: PollConfig
    redaction: RedactionConfig
    chainlog_to_mesh: ChainlogToMeshConfig


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path).expanduser().resolve()
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"Config file not found: {config_path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Config file is not valid JSON: {exc}") from exc

    if not isinstance(raw, Mapping):
        raise ConfigError("Config root must be a JSON object.")

    _reject_inline_secrets(raw)
    base_dir = config_path.parent

    mesh_raw = _mapping(raw, "mesh")
    rooms_raw = _list(mesh_raw, "rooms")
    rooms = tuple(_parse_room(item, index) for index, item in enumerate(rooms_raw))
    if not rooms:
        raise ConfigError("mesh.rooms must include at least one room.")

    mesh = MeshConfig(
        base_url=_url(_string(mesh_raw, "base_url")),
        token_env=_optional_string(mesh_raw, "token_env"),
        signature_secret_env=_optional_string(mesh_raw, "signature_secret_env"),
        rooms=rooms,
        timeout_seconds=_positive_float(mesh_raw, "timeout_seconds", 10.0),
    )

    chainlog_raw = _mapping(raw, "chainlog")
    chainlog = ChainlogConfig(
        enabled=_bool(chainlog_raw, "enabled", True),
        base_url=_url(_string(chainlog_raw, "base_url")),
        token_env=_optional_string(chainlog_raw, "token_env"),
        ingest_path=_path_fragment(_string(chainlog_raw, "ingest_path", "/events")),
        poll_path=_path_fragment(_string(chainlog_raw, "poll_path", "/events")),
        source=_string(chainlog_raw, "source", "mesh-room-bridge"),
        timeout_seconds=_positive_float(chainlog_raw, "timeout_seconds", 10.0),
    )

    discord_raw = _optional_mapping(raw, "discord")
    discord = DiscordConfig(
        enabled=_bool(discord_raw, "enabled", False),
        webhook_url_env=_optional_string(discord_raw, "webhook_url_env"),
        timeout_seconds=_positive_float(discord_raw, "timeout_seconds", 10.0),
    )
    if discord.enabled and not discord.webhook_url_env:
        raise ConfigError("discord.webhook_url_env is required when discord.enabled is true.")

    outputs_raw = _optional_mapping(raw, "outputs")
    outputs = OutputConfig(
        sqlite_path=_resolve_path(base_dir, _string(outputs_raw, "sqlite_path", "data/history.sqlite3")),
        jsonl_path=_resolve_path(base_dir, _string(outputs_raw, "jsonl_path", "data/events.jsonl")),
        write_jsonl=_bool(outputs_raw, "write_jsonl", True),
        publish_chainlog=_bool(outputs_raw, "publish_chainlog", True),
        publish_discord=_bool(outputs_raw, "publish_discord", False),
    )

    poll_raw = _optional_mapping(raw, "poll")
    poll = PollConfig(
        interval_seconds=_positive_float(poll_raw, "interval_seconds", 30.0),
        since_minutes=_positive_float(poll_raw, "since_minutes", 15.0),
        page_size=_positive_int(poll_raw, "page_size", 100),
        max_iterations=_optional_positive_int(poll_raw, "max_iterations"),
    )

    redaction_raw = _optional_mapping(raw, "redaction")
    redaction_patterns = tuple(
        _parse_redaction_pattern(item, index)
        for index, item in enumerate(_list(redaction_raw, "patterns", default=[]))
    )
    redaction = RedactionConfig(
        patterns=redaction_patterns,
        max_message_chars=_positive_int(redaction_raw, "max_message_chars", 2000),
    )

    ctm_raw = _optional_mapping(raw, "chainlog_to_mesh")
    chainlog_to_mesh = ChainlogToMeshConfig(
        enabled=_bool(ctm_raw, "enabled", False),
        room_id=_optional_string(ctm_raw, "room_id"),
        event_types=tuple(_string_list(ctm_raw, "event_types", default=[])),
        prefix=_string(ctm_raw, "prefix", "Chainlog"),
    )
    if chainlog_to_mesh.enabled:
        if not chainlog_to_mesh.room_id:
            raise ConfigError("chainlog_to_mesh.room_id is required when chainlog_to_mesh.enabled is true.")
        room_ids = {room.id for room in rooms}
        if chainlog_to_mesh.room_id not in room_ids:
            raise ConfigError("chainlog_to_mesh.room_id must match a configured mesh room id.")
        target = next(room for room in rooms if room.id == chainlog_to_mesh.room_id)
        if not target.chainlog_to_mesh_enabled:
            raise ConfigError("chainlog_to_mesh target room direction must be chainlog_to_mesh or both.")

    return AppConfig(
        config_path=config_path,
        mesh=mesh,
        chainlog=chainlog,
        discord=discord,
        outputs=outputs,
        poll=poll,
        redaction=redaction,
        chainlog_to_mesh=chainlog_to_mesh,
    )


def _parse_room(raw: Any, index: int) -> MeshRoomConfig:
    if not isinstance(raw, Mapping):
        raise ConfigError(f"mesh.rooms[{index}] must be an object.")
    room_id = _string(raw, "id")
    direction = _string(raw, "direction", "mesh_to_chainlog")
    if direction not in DIRECTIONS:
        raise ConfigError(f"mesh.rooms[{index}].direction must be one of {sorted(DIRECTIONS)}.")
    return MeshRoomConfig(
        id=room_id,
        name=_optional_string(raw, "name"),
        direction=direction,
        publish_to_chainlog=_bool(raw, "publish_to_chainlog", True),
        publish_to_jsonl=_bool(raw, "publish_to_jsonl", True),
        publish_to_discord=_bool(raw, "publish_to_discord", False),
    )


def _parse_redaction_pattern(raw: Any, index: int) -> RedactionPatternConfig:
    if not isinstance(raw, Mapping):
        raise ConfigError(f"redaction.patterns[{index}] must be an object.")
    name = _string(raw, "name")
    pattern = _string(raw, "pattern")
    try:
        re.compile(pattern)
    except re.error as exc:
        raise ConfigError(f"redaction.patterns[{index}] is not a valid regex: {exc}") from exc
    return RedactionPatternConfig(
        name=name,
        pattern=pattern,
        replacement=_string(raw, "replacement", "[REDACTED]"),
    )


def _reject_inline_secrets(value: Any, path: str = "$") -> None:
    if isinstance(value, Mapping):
        for key, child in value.items():
            key_text = str(key)
            if key_text.lower() in FORBIDDEN_SECRET_KEYS:
                raise ConfigError(
                    f"{path}.{key_text} looks like an inline secret; use an *_env config key instead."
                )
            _reject_inline_secrets(child, f"{path}.{key_text}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _reject_inline_secrets(child, f"{path}[{index}]")


def _mapping(raw: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    value = raw.get(key)
    if not isinstance(value, Mapping):
        raise ConfigError(f"{key} must be an object.")
    return value


def _optional_mapping(raw: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    value = raw.get(key, {})
    if not isinstance(value, Mapping):
        raise ConfigError(f"{key} must be an object when provided.")
    return value


def _list(raw: Mapping[str, Any], key: str, default: list[Any] | None = None) -> list[Any]:
    value = raw.get(key, default)
    if not isinstance(value, list):
        raise ConfigError(f"{key} must be a list.")
    return value


def _string(raw: Mapping[str, Any], key: str, default: str | None = None) -> str:
    value = raw.get(key, default)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{key} must be a non-empty string.")
    return value.strip()


def _optional_string(raw: Mapping[str, Any], key: str) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{key} must be a non-empty string when provided.")
    return value.strip()


def _string_list(raw: Mapping[str, Any], key: str, default: list[str] | None = None) -> list[str]:
    value = raw.get(key, default or [])
    if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
        raise ConfigError(f"{key} must be a list of non-empty strings.")
    return [item.strip() for item in value]


def _bool(raw: Mapping[str, Any], key: str, default: bool) -> bool:
    value = raw.get(key, default)
    if not isinstance(value, bool):
        raise ConfigError(f"{key} must be true or false.")
    return value


def _positive_float(raw: Mapping[str, Any], key: str, default: float) -> float:
    value = raw.get(key, default)
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
        raise ConfigError(f"{key} must be a positive number.")
    return float(value)


def _positive_int(raw: Mapping[str, Any], key: str, default: int) -> int:
    value = raw.get(key, default)
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ConfigError(f"{key} must be a positive integer.")
    return value


def _optional_positive_int(raw: Mapping[str, Any], key: str) -> int | None:
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ConfigError(f"{key} must be a positive integer when provided.")
    return value


def _url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ConfigError("URLs must be absolute http(s) URLs.")
    return value.rstrip("/")


def _path_fragment(value: str) -> str:
    if not value.startswith("/"):
        raise ConfigError("API paths must start with '/'.")
    return value


def _resolve_path(base_dir: Path, value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = base_dir / path
    return path.resolve()

