"""Event output publishers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Mapping
from urllib import error, request

from .config import OutputSettings


PostJson = Callable[[str, dict[str, Any], Mapping[str, str], float], None]


class OutputError(RuntimeError):
    pass


class EventPublisher:
    def __init__(
        self,
        settings: OutputSettings,
        *,
        env: Mapping[str, str],
        timeout_seconds: float = 20,
        post_json: PostJson | None = None,
    ) -> None:
        self.settings = settings
        self.env = env
        self.timeout_seconds = timeout_seconds
        self.post_json = post_json or _post_json

    def publish(self, events: list[dict[str, Any]]) -> list[str]:
        destinations: list[str] = []
        if self.settings.json_events_path:
            _append_jsonl(self.settings.json_events_path, events)
            destinations.append(f"json:{self.settings.json_events_path}")

        chainlog_url = _env_value(self.env, self.settings.chainlog.url_env)
        if chainlog_url:
            token = _env_value(self.env, self.settings.chainlog.token_env)
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            for event in events:
                self.post_json(chainlog_url, event, headers, self.timeout_seconds)
            destinations.append("chainlog")

        discord_url = _env_value(self.env, self.settings.discord.webhook_url_env)
        if discord_url:
            headers = {"Content-Type": "application/json"}
            for event in events:
                self.post_json(discord_url, _discord_payload(event), headers, self.timeout_seconds)
            destinations.append("discord")

        return destinations


def _append_jsonl(path: Path, events: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        for event in events:
            handle.write(json.dumps(event, sort_keys=True) + "\n")


def _env_value(env: Mapping[str, str], name: str | None) -> str | None:
    if not name:
        return None
    value = env.get(name)
    return value if value else None


def _discord_payload(event: dict[str, Any]) -> dict[str, Any]:
    repo = event.get("repo", {})
    summary = event.get("summary", {})
    full_name = repo.get("full_name", "unknown/repo")
    risk = summary.get("risk", "unknown")
    content = f"repo.pulse {full_name}: {risk} risk"
    fields = [
        {"name": "Open issues", "value": str(summary.get("open_issues", 0)), "inline": True},
        {"name": "Open PRs", "value": str(summary.get("open_pull_requests", 0)), "inline": True},
        {"name": "Recent commits", "value": str(summary.get("recent_commits", 0)), "inline": True},
        {"name": "Stale branches", "value": str(summary.get("stale_branches", 0)), "inline": True},
        {"name": "Workflow", "value": str(summary.get("workflow_conclusion", "unavailable")), "inline": True},
    ]
    return {
        "content": content,
        "embeds": [
            {
                "title": full_name,
                "url": repo.get("html_url"),
                "description": "; ".join(event.get("signals", []))[:300],
                "fields": fields,
            }
        ],
    }


def _post_json(url: str, payload: dict[str, Any], headers: Mapping[str, str], timeout_seconds: float) -> None:
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(url, data=body, headers=dict(headers), method="POST")
    try:
        with request.urlopen(req, timeout=timeout_seconds) as response:
            if response.status >= 300:
                raise OutputError(f"output returned HTTP {response.status}")
    except error.HTTPError as exc:
        raise OutputError(f"output returned HTTP {exc.code}") from exc
