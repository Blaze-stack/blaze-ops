from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlparse

from .config import OutputConfig


class OutputError(RuntimeError):
    """Raised when publishing a capacity event fails."""


@dataclass
class PublishResult:
    type: str
    status: str
    target: str = ""


class EventOutput(Protocol):
    type: str

    def publish(self, event: dict[str, Any]) -> PublishResult:
        ...


class JsonOutput:
    type = "json"

    def __init__(self, config: OutputConfig) -> None:
        self.path = config.path or "-"
        self.pretty = config.pretty

    def publish(self, event: dict[str, Any]) -> PublishResult:
        payload = json.dumps(event, indent=2 if self.pretty else None, sort_keys=self.pretty)
        if self.path == "-":
            print(payload)
            return PublishResult(type=self.type, status="written", target="stdout")
        path = Path(self.path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(payload + "\n", encoding="utf-8")
        return PublishResult(type=self.type, status="written", target=str(path))


class ChainlogOutput:
    type = "chainlog"

    def __init__(self, config: OutputConfig) -> None:
        if not config.url:
            raise OutputError("chainlog output requires url")
        self.url = config.url
        self.token = config.token
        self.timeout = config.timeout_seconds

    def publish(self, event: dict[str, Any]) -> PublishResult:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        _post_json(self.url, event, headers, self.timeout, "chainlog")
        return PublishResult(type=self.type, status="posted", target=_safe_target(self.url))


class DiscordOutput:
    type = "discord"

    def __init__(self, config: OutputConfig) -> None:
        if not config.webhook_url:
            raise OutputError("discord output requires webhook_url")
        self.webhook_url = config.webhook_url
        self.timeout = config.timeout_seconds

    def publish(self, event: dict[str, Any]) -> PublishResult:
        _post_json(self.webhook_url, _discord_payload(event), {"Content-Type": "application/json"}, self.timeout, "discord")
        return PublishResult(type=self.type, status="posted", target=_safe_target(self.webhook_url))


def build_output(config: OutputConfig) -> EventOutput:
    if config.type == "json":
        return JsonOutput(config)
    if config.type == "chainlog":
        return ChainlogOutput(config)
    if config.type == "discord":
        return DiscordOutput(config)
    raise OutputError(f"unsupported output type: {config.type}")


def publish_outputs(configs: list[OutputConfig], event: dict[str, Any], dry_run: bool = False) -> list[PublishResult]:
    results: list[PublishResult] = []
    for config in configs:
        if not config.enabled:
            continue
        if dry_run and config.type in {"chainlog", "discord"}:
            results.append(PublishResult(type=config.type, status="dry-run", target=_config_target(config)))
            continue
        results.append(build_output(config).publish(event))
    return results


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float, output_name: str) -> None:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            if status < 200 or status >= 300:
                raise OutputError(f"{output_name} output returned status {status}")
    except urllib.error.HTTPError as exc:
        raise OutputError(f"{output_name} output returned status {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise OutputError(f"{output_name} output failed for {_safe_target(url)}") from exc


def _discord_payload(event: dict[str, Any]) -> dict[str, Any]:
    summary = event.get("summary", {})
    rankings = event.get("rankings", [])
    top_lines = []
    for item in rankings[:5]:
        top_lines.append(
            f"#{item.get('rank')} {item.get('public_node_id')} "
            f"{item.get('region')} score={item.get('score')} flags={','.join(item.get('flags', []))}"
        )
    description = "\n".join(top_lines) if top_lines else "No capacity records were available."
    content = (
        "edgepower.capacity "
        f"{summary.get('healthy_nodes', 0)}/{summary.get('total_nodes', 0)} healthy, "
        f"{summary.get('stale_nodes', 0)} stale, "
        f"{summary.get('overloaded_nodes', 0)} overloaded, "
        f"pressure={summary.get('capacity_pressure', 'unknown')}"
    )
    return {
        "content": content[:1900],
        "embeds": [
            {
                "title": "EdgePower Capacity",
                "description": description[:3900],
                "fields": [
                    {"name": "CPU available", "value": str(summary.get("total_cpu_available", 0)), "inline": True},
                    {"name": "Memory GB available", "value": str(summary.get("total_memory_available_gb", 0)), "inline": True},
                    {"name": "GPU available", "value": str(summary.get("total_gpu_available", 0)), "inline": True},
                ],
                "footer": {"text": event.get("snapshot_id", "")},
                "timestamp": event.get("observed_at"),
            }
        ],
        "allowed_mentions": {"parse": []},
    }


def _safe_target(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"


def _config_target(config: OutputConfig) -> str:
    if config.type == "discord" and config.webhook_url:
        return _safe_target(config.webhook_url)
    if config.url:
        return _safe_target(config.url)
    if config.path:
        return config.path
    return ""
