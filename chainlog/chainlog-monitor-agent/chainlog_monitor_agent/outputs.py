from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, Iterable, List, Optional, TextIO

from .models import MonitorResult, OutputConfig, state_allows


class OutputError(RuntimeError):
    pass


class Output:
    def __init__(self, config: OutputConfig) -> None:
        self.config = config

    def send(self, results: List[MonitorResult]) -> None:
        raise NotImplementedError

    def selected_events(self, results: Iterable[MonitorResult]) -> List[Dict[str, Any]]:
        return [result.to_event() for result in results if state_allows(self.config.send, result.status)]


class ConsoleOutput(Output):
    def __init__(self, config: OutputConfig, stream: Optional[TextIO] = None) -> None:
        super().__init__(config)
        self.stream = stream or sys.stdout

    def send(self, results: List[MonitorResult]) -> None:
        for event in self.selected_events(results):
            print(json.dumps(event, sort_keys=True), file=self.stream)


class ChainlogOutput(Output):
    def send(self, results: List[MonitorResult]) -> None:
        if not self.config.url:
            raise OutputError("Chainlog output missing url")
        headers = {}
        if self.config.token:
            headers["Authorization"] = "Bearer %s" % self.config.token
        for event in self.selected_events(results):
            _post_json(self.config.url, build_chainlog_payload(event), timeout=self.config.timeout_seconds, headers=headers)


class DiscordOutput(Output):
    def send(self, results: List[MonitorResult]) -> None:
        if not self.config.webhook_url:
            raise OutputError("Discord output missing webhook_url")
        for event in self.selected_events(results):
            _post_json(
                self.config.webhook_url,
                build_discord_payload(event, self.config.username),
                timeout=self.config.timeout_seconds,
            )


def build_outputs(configs: List[OutputConfig]) -> List[Output]:
    outputs: List[Output] = []
    for config in configs:
        if not config.enabled:
            continue
        if config.type == "console":
            outputs.append(ConsoleOutput(config))
        elif config.type == "chainlog":
            outputs.append(ChainlogOutput(config))
        elif config.type == "discord":
            outputs.append(DiscordOutput(config))
    return outputs


def dry_run_outputs() -> List[Output]:
    return [ConsoleOutput(OutputConfig(type="console", send="all"))]


def send_outputs(outputs: List[Output], results: List[MonitorResult]) -> List[str]:
    errors: List[str] = []
    for output in outputs:
        try:
            output.send(results)
        except OutputError as exc:
            errors.append("%s: %s" % (output.__class__.__name__, exc))
    return errors


def build_chainlog_payload(event: Dict[str, Any]) -> Dict[str, Any]:
    payload = dict(event)
    payload["chainlog_event"] = True
    return payload


def build_discord_payload(event: Dict[str, Any], username: str = "Chainlog Monitor Agent") -> Dict[str, Any]:
    pieces = [
        "[%s] %s" % (str(event.get("severity", "info")).upper(), event.get("monitor", "monitor")),
        str(event.get("status", "unknown")),
        str(event.get("message", "")),
        "target=%s" % event.get("target", "unknown"),
    ]
    latency = event.get("latency_ms")
    if latency is not None:
        pieces.append("latency=%sms" % latency)
    return {
        "username": username,
        "content": " | ".join(pieces)[:1900],
        "allowed_mentions": {"parse": []},
    }


def _post_json(url: str, body: Dict[str, Any], timeout: float, headers: Optional[Dict[str, str]] = None) -> None:
    request_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "chainlog-monitor-agent/0.1",
    }
    request_headers.update(headers or {})
    data = json.dumps(body, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=request_headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if int(getattr(response, "status", response.getcode())) >= 400:
                raise OutputError("Output endpoint returned HTTP %s" % response.status)
    except urllib.error.HTTPError as exc:
        raise OutputError("Output endpoint returned HTTP %s" % exc.code) from exc
    except urllib.error.URLError as exc:
        raise OutputError("Failed to send output") from exc
