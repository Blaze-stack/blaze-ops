from __future__ import annotations

import json
import os
import sys
from typing import Any
from urllib.request import Request, urlopen
from uuid import uuid4

from .models import MarketRecord, OutputResult, utc_now_iso


MARKET_DISCLAIMER = "Market data logging only; no brokerage orders, money movement, or trade execution."


class OutputError(RuntimeError):
    """Raised when an output cannot publish an event."""


def build_snapshot_event(record: MarketRecord, indicators: dict[str, float]) -> dict[str, Any]:
    return {
        "type": "market.snapshot",
        "version": 1,
        "id": str(uuid4()),
        "created_at": utc_now_iso(),
        "source": record.source,
        "symbol": record.symbol,
        "interval": record.interval,
        "observed_at": record.timestamp,
        "market": record.public_market(),
        "indicators": dict(indicators),
        "disclaimer": MARKET_DISCLAIMER,
    }


def build_alert_event(record: MarketRecord, alert: dict[str, Any], indicators: dict[str, float]) -> dict[str, Any]:
    return {
        "type": "market.alert",
        "version": 1,
        "id": str(uuid4()),
        "created_at": utc_now_iso(),
        "source": record.source,
        "symbol": record.symbol,
        "interval": record.interval,
        "observed_at": record.timestamp,
        "market": record.public_market(),
        "indicators": dict(indicators),
        "alert": dict(alert),
        "disclaimer": MARKET_DISCLAIMER,
    }


def discord_payload(event: dict[str, Any]) -> dict[str, Any]:
    symbol = str(event.get("symbol", "UNKNOWN"))
    event_type = str(event.get("type", "market.event"))
    market = event.get("market", {}) if isinstance(event.get("market"), dict) else {}
    close_or_price = market.get("close") if market.get("close") is not None else market.get("price")
    if event_type == "market.alert":
        alert = event.get("alert", {}) if isinstance(event.get("alert"), dict) else {}
        title = f"{symbol} market alert"
        description = str(alert.get("message", "Market alert fired."))
        color = 15_158_895
    else:
        title = f"{symbol} market snapshot"
        description = f"Latest normalized value: {close_or_price}"
        color = 3_449_000
    fields = [
        {"name": "Event", "value": event_type, "inline": True},
        {"name": "Source", "value": str(event.get("source", "unknown")), "inline": True},
        {"name": "Interval", "value": str(event.get("interval", "snapshot")), "inline": True},
        {"name": "Observed", "value": str(event.get("observed_at", "")), "inline": False},
    ]
    return {
        "content": f"`{event_type}` {symbol}",
        "embeds": [
            {
                "title": title,
                "description": description,
                "color": color,
                "fields": fields,
                "footer": {"text": MARKET_DISCLAIMER},
            }
        ],
    }


def publish_event(outputs: list[dict[str, Any]], event: dict[str, Any]) -> list[OutputResult]:
    results: list[OutputResult] = []
    for output in outputs:
        output_type = str(output.get("type"))
        if not bool(output.get("enabled", True)):
            results.append(OutputResult(output_type=output_type, status="skipped", detail="disabled"))
            continue
        try:
            if output_type == "stdout":
                print(json.dumps(event, sort_keys=True), file=sys.stdout)
                results.append(OutputResult(output_type=output_type, status="delivered", detail="stdout"))
            elif output_type == "chainlog":
                _post_json(str(output["url"]), event, timeout=int(output.get("timeout_seconds", 10)))
                results.append(OutputResult(output_type=output_type, status="delivered", detail="http-json"))
            elif output_type == "discord":
                webhook_url = _discord_webhook_url(output)
                _post_json(webhook_url, discord_payload(event), timeout=int(output.get("timeout_seconds", 10)))
                results.append(OutputResult(output_type=output_type, status="delivered", detail="webhook"))
            else:
                results.append(OutputResult(output_type=output_type, status="error", detail="unsupported-output"))
        except Exception:
            results.append(OutputResult(output_type=output_type, status="error", detail="publish-failed"))
    return results


def _discord_webhook_url(output: dict[str, Any]) -> str:
    env_name = output.get("webhook_url_env")
    if env_name:
        value = os.environ.get(str(env_name))
        if value:
            return value
        raise OutputError(f"Discord output requires environment variable {env_name}.")
    url = output.get("webhook_url")
    if not url:
        raise OutputError("Discord output requires a webhook URL.")
    return str(url)


def _post_json(url: str, payload: dict[str, Any], timeout: int = 10) -> None:
    encoded = json.dumps(payload).encode("utf-8")
    request = Request(
        url,
        data=encoded,
        headers={"Content-Type": "application/json", "User-Agent": "market-data-chain/0.1"},
        method="POST",
    )
    with urlopen(request, timeout=timeout) as response:
        status = getattr(response, "status", 200)
        if int(status) >= 400:
            raise OutputError(f"Output endpoint returned HTTP {status}.")
