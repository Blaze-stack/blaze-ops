from __future__ import annotations

import json
import os
from typing import Iterable

import requests

from .models import Alert


def emit_console(alerts: Iterable[Alert]) -> None:
    for alert in alerts:
        print(json.dumps(alert.to_dict(), sort_keys=True), flush=True)


def emit_discord(alerts: Iterable[Alert], webhook_url: str | None = None) -> list[int]:
    url = webhook_url or os.environ.get("DISCORD_WEBHOOK_URL")
    if not url:
        return []
    statuses = []
    for alert in alerts:
        payload = {
            "content": f"[{alert.severity.upper()}] {alert.message}",
            "embeds": [
                {
                    "title": f"{alert.symbol} {alert.rule_type}",
                    "description": alert.to_dict()["disclaimer"],
                    "fields": [
                        {"name": "Price", "value": str(alert.price), "inline": True},
                        {"name": "Action", "value": alert.action or "alert-only", "inline": True},
                    ],
                }
            ],
        }
        response = requests.post(url, json=payload, timeout=15)
        response.raise_for_status()
        statuses.append(response.status_code)
    return statuses


def emit_chainlog(alerts: Iterable[Alert], chainlog_url: str | None = None) -> list[int]:
    url = chainlog_url or os.environ.get("CHAINLOG_URL")
    if not url:
        return []
    statuses = []
    for alert in alerts:
        response = requests.post(url, json={"event": "market_alert", "payload": alert.to_dict()}, timeout=15)
        response.raise_for_status()
        statuses.append(response.status_code)
    return statuses
