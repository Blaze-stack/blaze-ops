from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_CONFIG_CANDIDATES = ("chainmesh.json", ".chainmesh.json")


class ConfigError(ValueError):
    """Raised when a chainmesh config file is missing or invalid."""


@dataclass(frozen=True)
class ServiceConfig:
    base_url: str
    endpoints: dict[str, str] = field(default_factory=dict)
    timeout_seconds: float = 10.0
    token_env: str | None = None
    headers: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_mapping(
        cls,
        value: dict[str, Any] | None,
        *,
        service_name: str,
        default_endpoints: dict[str, str],
    ) -> "ServiceConfig | None":
        if value is None:
            return None
        if not isinstance(value, dict):
            raise ConfigError(f"{service_name} config must be an object")

        base_url = value.get("base_url")
        if not isinstance(base_url, str) or not base_url.strip():
            raise ConfigError(f"{service_name}.base_url is required")

        endpoints = dict(default_endpoints)
        raw_endpoints = value.get("endpoints", {})
        if raw_endpoints is None:
            raw_endpoints = {}
        if not isinstance(raw_endpoints, dict):
            raise ConfigError(f"{service_name}.endpoints must be an object")
        for name, path in raw_endpoints.items():
            if not isinstance(name, str) or not isinstance(path, str):
                raise ConfigError(f"{service_name}.endpoints entries must be strings")
            endpoints[name] = path

        headers = value.get("headers", {})
        if headers is None:
            headers = {}
        if not isinstance(headers, dict):
            raise ConfigError(f"{service_name}.headers must be an object")
        clean_headers = {}
        for name, header_value in headers.items():
            if not isinstance(name, str) or not isinstance(header_value, str):
                raise ConfigError(f"{service_name}.headers entries must be strings")
            clean_headers[name] = header_value

        timeout = value.get("timeout_seconds", 10.0)
        if not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ConfigError(f"{service_name}.timeout_seconds must be a positive number")

        token_env = value.get("token_env")
        if token_env is not None and (not isinstance(token_env, str) or not token_env.strip()):
            raise ConfigError(f"{service_name}.token_env must be a non-empty string when set")

        return cls(
            base_url=base_url.strip(),
            endpoints=endpoints,
            timeout_seconds=float(timeout),
            token_env=token_env.strip() if isinstance(token_env, str) else None,
            headers=clean_headers,
        )

    def endpoint(self, name: str) -> str:
        try:
            return self.endpoints[name]
        except KeyError as exc:
            raise ConfigError(f"Missing endpoint '{name}' for service") from exc


@dataclass(frozen=True)
class ProfileConfig:
    name: str
    chainlog: ServiceConfig | None = None
    mesh: ServiceConfig | None = None

    def require_chainlog(self) -> ServiceConfig:
        if self.chainlog is None:
            raise ConfigError(f"Profile '{self.name}' has no chainlog service")
        return self.chainlog

    def require_mesh(self) -> ServiceConfig:
        if self.mesh is None:
            raise ConfigError(f"Profile '{self.name}' has no mesh service")
        return self.mesh


@dataclass(frozen=True)
class Config:
    path: Path
    active_profile: str
    profiles: dict[str, ProfileConfig]

    def profile(self, name: str | None = None) -> ProfileConfig:
        selected = name or self.active_profile
        try:
            return self.profiles[selected]
        except KeyError as exc:
            available = ", ".join(sorted(self.profiles)) or "<none>"
            raise ConfigError(f"Profile '{selected}' not found. Available: {available}") from exc


def find_default_config(start: Path | None = None) -> Path:
    env_path = os.environ.get("CHAINMESH_CONFIG")
    if env_path:
        return Path(env_path).expanduser()

    base = start or Path.cwd()
    for candidate in DEFAULT_CONFIG_CANDIDATES:
        path = base / candidate
        if path.exists():
            return path
    raise ConfigError(
        "No config file provided. Use --config, set CHAINMESH_CONFIG, "
        "or create chainmesh.json in the current directory."
    )


def load_config(path: str | Path | None = None) -> Config:
    config_path = Path(path).expanduser() if path is not None else find_default_config()
    if not config_path.exists():
        raise ConfigError(f"Config file not found: {config_path}")

    try:
        raw = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Invalid JSON in config file: {exc}") from exc

    if not isinstance(raw, dict):
        raise ConfigError("Config root must be an object")

    raw_profiles = raw.get("profiles")
    if not isinstance(raw_profiles, dict) or not raw_profiles:
        raise ConfigError("Config must include a non-empty profiles object")

    profiles: dict[str, ProfileConfig] = {}
    for name, profile_value in raw_profiles.items():
        if not isinstance(name, str) or not name.strip():
            raise ConfigError("Profile names must be non-empty strings")
        if not isinstance(profile_value, dict):
            raise ConfigError(f"Profile '{name}' must be an object")
        chainlog = ServiceConfig.from_mapping(
            profile_value.get("chainlog"),
            service_name=f"profiles.{name}.chainlog",
            default_endpoints={"events": "/events"},
        )
        mesh = ServiceConfig.from_mapping(
            profile_value.get("mesh"),
            service_name=f"profiles.{name}.mesh",
            default_endpoints={
                "rooms": "/rooms",
                "messages": "/rooms/{room}/messages",
                "post_message": "/rooms/{room}/messages",
            },
        )
        if chainlog is None and mesh is None:
            raise ConfigError(f"Profile '{name}' must define chainlog, mesh, or both")
        profiles[name] = ProfileConfig(name=name, chainlog=chainlog, mesh=mesh)

    active = raw.get("active_profile")
    if active is None:
        active = next(iter(profiles))
    if not isinstance(active, str) or not active.strip():
        raise ConfigError("active_profile must be a non-empty string when set")

    config = Config(path=config_path, active_profile=active.strip(), profiles=profiles)
    config.profile()
    return config
