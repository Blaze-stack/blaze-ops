from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Optional


DEFAULT_PROFILE = "default"


@dataclass(frozen=True)
class ClientConfig:
    base_url: str
    room: str
    sender: str
    post_secret: Optional[str] = None


def default_profiles_path() -> Path:
    override = os.getenv("MESH_RELAY_PROFILES")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".mesh-relay-client" / "profiles.json"


def load_profiles(path: Optional[Path] = None) -> dict[str, dict[str, Any]]:
    profile_path = path or default_profiles_path()
    if not profile_path.exists():
        return {}
    with profile_path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    if not isinstance(raw, dict):
        raise ValueError("profiles file must contain a JSON object")
    profiles = raw.get("profiles", raw)
    if not isinstance(profiles, dict):
        raise ValueError("profiles must be a JSON object")
    result: dict[str, dict[str, Any]] = {}
    for name, value in profiles.items():
        if not isinstance(value, dict):
            raise ValueError(f"profile {name!r} must be an object")
        result[str(name)] = dict(value)
    return result


def resolve_config(
    *,
    args: Any,
    env: Mapping[str, str] = os.environ,
    profiles: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> ClientConfig:
    profile_name = getattr(args, "profile", None) or DEFAULT_PROFILE
    profile = dict((profiles or {}).get(profile_name, {}))

    base_url = first_value(
        getattr(args, "url", None),
        env.get("MESH_RELAY_URL"),
        profile.get("url"),
        profile.get("base_url"),
    )
    room = first_value(getattr(args, "room", None), env.get("MESH_RELAY_ROOM"), profile.get("room"))
    sender = first_value(
        getattr(args, "sender", None),
        env.get("MESH_RELAY_SENDER"),
        profile.get("sender"),
    )
    post_secret = first_value(
        getattr(args, "post_secret", None),
        env.get("MESH_RELAY_POST_SECRET"),
        env.get("MESH_RELAY_POST_SHARED_SECRET"),
        profile.get("post_secret"),
    )

    missing = []
    if not base_url:
        missing.append("url")
    if not room:
        missing.append("room")
    if not sender:
        missing.append("sender")
    if missing:
        names = ", ".join(missing)
        raise ValueError(
            f"missing required config: {names}. Provide flags, environment variables, or a profile."
        )

    return ClientConfig(
        base_url=normalize_base_url(str(base_url)),
        room=str(room).strip(),
        sender=str(sender).strip(),
        post_secret=str(post_secret).strip() if post_secret else None,
    )


def first_value(*values: Any) -> Optional[Any]:
    for value in values:
        if value is not None and str(value).strip() != "":
            return value
    return None


def normalize_base_url(value: str) -> str:
    normalized = value.strip().rstrip("/")
    if not normalized:
        raise ValueError("url is required")
    if not normalized.startswith(("http://", "https://")):
        raise ValueError("url must start with http:// or https://")
    return normalized
