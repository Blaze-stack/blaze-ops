from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping


def _parse_ids(raw: str | None, name: str) -> frozenset[int]:
    if not raw:
        return frozenset()

    ids: set[int] = set()
    for part in raw.split(","):
        value = part.strip()
        if not value:
            continue
        if not value.isdigit():
            raise ValueError(f"{name} contains a non-numeric Discord ID: {value!r}")
        ids.add(int(value))
    return frozenset(ids)


def _optional_url(raw: str | None) -> str | None:
    if not raw or not raw.strip():
        return None
    return raw.strip().rstrip("/")


@dataclass(frozen=True)
class BotConfig:
    discord_bot_token: str
    allowed_guild_ids: frozenset[int]
    allowed_user_ids: frozenset[int]
    allowed_role_ids: frozenset[int]
    chainlog_url: str | None
    edgepower_coordinator_url: str | None
    public_ops_status_url: str | None
    mesh_relay_url: str | None
    http_timeout_seconds: float = 8.0

    @property
    def has_allowlist(self) -> bool:
        return bool(
            self.allowed_guild_ids or self.allowed_user_ids or self.allowed_role_ids
        )


def load_config(env: Mapping[str, str] | None = None) -> BotConfig:
    source = env if env is not None else os.environ
    token = source.get("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        raise ValueError("DISCORD_BOT_TOKEN is required")

    timeout_raw = source.get("OPS_HTTP_TIMEOUT_SECONDS", "8").strip()
    try:
        timeout = float(timeout_raw)
    except ValueError as exc:
        raise ValueError("OPS_HTTP_TIMEOUT_SECONDS must be a number") from exc
    if timeout <= 0:
        raise ValueError("OPS_HTTP_TIMEOUT_SECONDS must be greater than zero")

    return BotConfig(
        discord_bot_token=token,
        allowed_guild_ids=_parse_ids(
            source.get("DISCORD_ALLOWED_GUILD_IDS"), "DISCORD_ALLOWED_GUILD_IDS"
        ),
        allowed_user_ids=_parse_ids(
            source.get("DISCORD_ALLOWED_USER_IDS"), "DISCORD_ALLOWED_USER_IDS"
        ),
        allowed_role_ids=_parse_ids(
            source.get("DISCORD_ALLOWED_ROLE_IDS"), "DISCORD_ALLOWED_ROLE_IDS"
        ),
        chainlog_url=_optional_url(source.get("CHAINLOG_URL")),
        edgepower_coordinator_url=_optional_url(
            source.get("EDGEPOWER_COORDINATOR_URL")
        ),
        public_ops_status_url=_optional_url(source.get("PUBLIC_OPS_STATUS_URL")),
        mesh_relay_url=_optional_url(source.get("MESH_RELAY_URL")),
        http_timeout_seconds=timeout,
    )
