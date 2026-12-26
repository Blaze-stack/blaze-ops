from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Mapping

from .http import HttpTransport, UrllibTransport


class JsonlOutput:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def publish(self, event: Mapping[str, Any]) -> None:
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(dict(event), ensure_ascii=False, sort_keys=True))
            handle.write("\n")


class DiscordWebhookOutput:
    def __init__(
        self,
        *,
        webhook_url_env: str,
        timeout_seconds: float = 10.0,
        transport: HttpTransport | None = None,
    ) -> None:
        self.webhook_url_env = webhook_url_env
        self.timeout_seconds = timeout_seconds
        self.transport = transport or UrllibTransport()

    def publish(self, event: Mapping[str, Any]) -> None:
        webhook_url = os.environ.get(self.webhook_url_env)
        if not webhook_url:
            raise RuntimeError("Discord webhook environment variable is not set.")
        summary = neutralize_mentions(str(event.get("summary") or "Mesh room activity"))
        self.transport.request(
            "POST",
            webhook_url,
            json_body={
                "content": summary[:1900],
                "allowed_mentions": {"parse": []},
            },
            timeout=self.timeout_seconds,
        )


def neutralize_mentions(value: str) -> str:
    return value.replace("@", "@\u200b")

