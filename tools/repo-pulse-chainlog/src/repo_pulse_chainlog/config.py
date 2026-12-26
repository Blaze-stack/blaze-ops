"""Configuration loading and validation."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class RepoTarget:
    owner: str
    name: str
    label: str | None = None
    stale_branch_days: int | None = None
    max_branches: int | None = None
    max_commits: int | None = None
    max_workflow_runs: int | None = None

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"


@dataclass(frozen=True)
class Defaults:
    recent_commit_days: int = 14
    stale_branch_days: int = 90
    max_commits: int = 25
    max_branches: int = 40
    max_workflow_runs: int = 10


@dataclass(frozen=True)
class GitHubSettings:
    token_env: str = "GITHUB_TOKEN"
    base_url: str = "https://api.github.com"
    timeout_seconds: float = 20


@dataclass(frozen=True)
class HistorySettings:
    sqlite_path: Path
    json_path: Path | None = None


@dataclass(frozen=True)
class ChainlogSettings:
    url_env: str | None = None
    token_env: str | None = None


@dataclass(frozen=True)
class DiscordSettings:
    webhook_url_env: str | None = None


@dataclass(frozen=True)
class OutputSettings:
    json_events_path: Path | None = None
    chainlog: ChainlogSettings = ChainlogSettings()
    discord: DiscordSettings = DiscordSettings()


@dataclass(frozen=True)
class LoopSettings:
    interval_seconds: int = 900


@dataclass(frozen=True)
class AppConfig:
    repos: tuple[RepoTarget, ...]
    github: GitHubSettings
    defaults: Defaults
    history: HistorySettings
    outputs: OutputSettings
    loop: LoopSettings
    config_dir: Path

    def with_repos(self, repos: list[RepoTarget]) -> "AppConfig":
        return replace(self, repos=tuple(repos))


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    return parse_config(raw, config_path.parent.resolve())


def parse_config(raw: dict[str, Any], config_dir: Path | None = None) -> AppConfig:
    base_dir = config_dir or Path.cwd()
    defaults = _parse_defaults(raw.get("defaults", {}))
    github = _parse_github(raw.get("github", {}))
    loop = _parse_loop(raw.get("loop", {}))
    history = _parse_history(raw.get("history", {}), base_dir)
    outputs = _parse_outputs(raw.get("outputs", {}), base_dir)
    repos = tuple(_parse_repo(item) for item in raw.get("repos", []))
    return AppConfig(
        repos=repos,
        github=github,
        defaults=defaults,
        history=history,
        outputs=outputs,
        loop=loop,
        config_dir=base_dir,
    )


def default_config(base_dir: Path | None = None) -> AppConfig:
    config_dir = (base_dir or Path.cwd()).resolve()
    return AppConfig(
        repos=(),
        github=GitHubSettings(),
        defaults=Defaults(),
        history=HistorySettings(sqlite_path=config_dir / ".repo-pulse" / "history.sqlite3"),
        outputs=OutputSettings(json_events_path=config_dir / ".repo-pulse" / "events.jsonl"),
        loop=LoopSettings(),
        config_dir=config_dir,
    )


def repo_from_slug(slug: str) -> RepoTarget:
    parts = slug.strip().split("/")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError(f"Repository must use owner/name format: {slug}")
    return RepoTarget(owner=parts[0], name=parts[1])


def _parse_repo(raw: dict[str, Any]) -> RepoTarget:
    if "slug" in raw:
        target = repo_from_slug(str(raw["slug"]))
        owner = target.owner
        name = target.name
    else:
        owner = _required_str(raw, "owner")
        name = _required_str(raw, "name")
    return RepoTarget(
        owner=owner,
        name=name,
        label=_optional_str(raw, "label"),
        stale_branch_days=_optional_int(raw, "stale_branch_days"),
        max_branches=_optional_int(raw, "max_branches"),
        max_commits=_optional_int(raw, "max_commits"),
        max_workflow_runs=_optional_int(raw, "max_workflow_runs"),
    )


def _parse_defaults(raw: dict[str, Any]) -> Defaults:
    return Defaults(
        recent_commit_days=int(raw.get("recent_commit_days", 14)),
        stale_branch_days=int(raw.get("stale_branch_days", 90)),
        max_commits=int(raw.get("max_commits", 25)),
        max_branches=int(raw.get("max_branches", 40)),
        max_workflow_runs=int(raw.get("max_workflow_runs", 10)),
    )


def _parse_github(raw: dict[str, Any]) -> GitHubSettings:
    return GitHubSettings(
        token_env=str(raw.get("token_env", "GITHUB_TOKEN")),
        base_url=str(raw.get("base_url", "https://api.github.com")),
        timeout_seconds=float(raw.get("timeout_seconds", 20)),
    )


def _parse_loop(raw: dict[str, Any]) -> LoopSettings:
    return LoopSettings(interval_seconds=int(raw.get("interval_seconds", 900)))


def _parse_history(raw: dict[str, Any], base_dir: Path) -> HistorySettings:
    sqlite_value = raw.get("sqlite_path", ".repo-pulse/history.sqlite3")
    json_value = raw.get("json_path")
    return HistorySettings(
        sqlite_path=_resolve_path(sqlite_value, base_dir),
        json_path=_resolve_path(json_value, base_dir) if json_value else None,
    )


def _parse_outputs(raw: dict[str, Any], base_dir: Path) -> OutputSettings:
    chainlog = raw.get("chainlog", {}) or {}
    discord = raw.get("discord", {}) or {}
    json_events = raw.get("json_events_path")
    return OutputSettings(
        json_events_path=_resolve_path(json_events, base_dir) if json_events else None,
        chainlog=ChainlogSettings(
            url_env=_optional_str(chainlog, "url_env"),
            token_env=_optional_str(chainlog, "token_env"),
        ),
        discord=DiscordSettings(webhook_url_env=_optional_str(discord, "webhook_url_env")),
    )


def _resolve_path(value: Any, base_dir: Path) -> Path:
    path = Path(str(value))
    if path.is_absolute():
        return path
    return (base_dir / path).resolve()


def _required_str(raw: dict[str, Any], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Missing required string field: {key}")
    return value


def _optional_str(raw: dict[str, Any], key: str) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise ValueError(f"Expected non-empty string field: {key}")
    return value


def _optional_int(raw: dict[str, Any], key: str) -> int | None:
    value = raw.get(key)
    if value is None:
        return None
    return int(value)
