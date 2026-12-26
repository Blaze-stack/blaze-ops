from __future__ import annotations

import csv
import json
import os
from io import StringIO
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .config import reject_broker_action_url
from .models import MarketRecord
from .normalize import get_path, normalize_records


class FeedError(RuntimeError):
    """Raised when a feed cannot be fetched or parsed."""


DEFAULT_TIMEOUT_SECONDS = 10
ALPACA_BAR_MAPPING = {
    "symbol": "symbol",
    "timestamp": "t",
    "open": "o",
    "high": "h",
    "low": "l",
    "close": "c",
    "volume": "v",
}


def fetch_feed(feed: dict[str, Any]) -> list[MarketRecord]:
    feed_type = feed.get("type")
    if feed_type == "http_json":
        return _fetch_http_json(feed)
    if feed_type == "http_csv":
        return _fetch_http_csv(feed)
    if feed_type == "alpaca_bars":
        return _fetch_alpaca_bars(feed)
    raise FeedError(f"Unsupported feed type: {feed_type}")


def fetch_url(url: str, headers: dict[str, str] | None = None, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> bytes:
    reject_broker_action_url(url)
    clean_headers = {"User-Agent": "market-data-chain/0.1"}
    clean_headers.update(headers or {})
    request = Request(url, headers=clean_headers, method="GET")
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.read()
    except HTTPError as exc:
        raise FeedError(f"Feed request failed with HTTP {exc.code}.") from exc
    except URLError as exc:
        raise FeedError("Feed request failed before receiving a response.") from exc


def parse_json_records(payload: bytes | str, records_path: str | None = None) -> list[dict[str, Any]]:
    data = json.loads(payload.decode("utf-8") if isinstance(payload, bytes) else payload)
    if records_path:
        data = get_path(data, records_path)
    elif isinstance(data, dict):
        for key in ("data", "items", "results", "records"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
    if isinstance(data, dict):
        return [data]
    if not isinstance(data, list):
        raise FeedError("JSON feed did not resolve to an object or list of objects.")
    if not all(isinstance(row, dict) for row in data):
        raise FeedError("JSON feed records must be objects.")
    return data


def parse_csv_records(payload: bytes | str, delimiter: str = ",") -> list[dict[str, Any]]:
    text = payload.decode("utf-8-sig") if isinstance(payload, bytes) else payload
    reader = csv.DictReader(StringIO(text), delimiter=delimiter)
    rows = [dict(row) for row in reader]
    if not rows:
        raise FeedError("CSV feed contained no rows.")
    return rows


def _fetch_http_json(feed: dict[str, Any]) -> list[MarketRecord]:
    url = str(feed["url"])
    payload = fetch_url(url, headers=_resolve_headers(feed), timeout=int(feed.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS)))
    rows = parse_json_records(payload, records_path=feed.get("records_path"))
    return normalize_records(
        rows,
        mapping=feed.get("mapping"),
        source=str(feed["name"]),
        interval=str(feed.get("interval", "snapshot")),
    )


def _fetch_http_csv(feed: dict[str, Any]) -> list[MarketRecord]:
    url = str(feed["url"])
    payload = fetch_url(url, headers=_resolve_headers(feed), timeout=int(feed.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS)))
    rows = parse_csv_records(payload, delimiter=str(feed.get("delimiter", ",")))
    return normalize_records(
        rows,
        mapping=feed.get("mapping"),
        source=str(feed["name"]),
        interval=str(feed.get("interval", "snapshot")),
    )


def _fetch_alpaca_bars(feed: dict[str, Any]) -> list[MarketRecord]:
    base_url = str(feed.get("base_url", "https://data.alpaca.markets")).rstrip("/")
    endpoint = str(feed.get("endpoint", "/v2/stocks/bars"))
    if not endpoint.startswith("/"):
        endpoint = "/" + endpoint
    reject_broker_action_url(base_url + endpoint)

    api_key_name = str(feed["api_key_env"])
    secret_key_name = str(feed["secret_key_env"])
    api_key = os.environ.get(api_key_name)
    secret_key = os.environ.get(secret_key_name)
    if not api_key or not secret_key:
        raise FeedError(f"Alpaca feed requires environment variables {api_key_name} and {secret_key_name}.")

    symbols = [str(symbol).upper() for symbol in feed["symbols"]]
    query = urlencode(
        {
            "symbols": ",".join(symbols),
            "timeframe": str(feed.get("timeframe", "1Min")),
            "limit": int(feed.get("limit", 1)),
        }
    )
    url = f"{base_url}{endpoint}?{query}"
    payload = fetch_url(
        url,
        headers={
            "APCA-API-KEY-ID": api_key,
            "APCA-API-SECRET-KEY": secret_key,
        },
        timeout=int(feed.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS)),
    )
    data = json.loads(payload.decode("utf-8"))
    rows = _alpaca_bar_rows(data)
    return normalize_records(
        rows,
        mapping=feed.get("mapping") or ALPACA_BAR_MAPPING,
        source=str(feed["name"]),
        interval=str(feed.get("interval", feed.get("timeframe", "1Min"))),
    )


def _alpaca_bar_rows(data: dict[str, Any]) -> list[dict[str, Any]]:
    bars = data.get("bars")
    if not isinstance(bars, dict):
        raise FeedError("Alpaca bar response requires a bars object keyed by symbol.")
    rows: list[dict[str, Any]] = []
    for symbol, symbol_bars in bars.items():
        if not isinstance(symbol_bars, list):
            continue
        for bar in symbol_bars:
            if isinstance(bar, dict):
                row = dict(bar)
                row["symbol"] = symbol
                rows.append(row)
    if not rows:
        raise FeedError("Alpaca bar response contained no bars.")
    return rows


def _resolve_headers(feed: dict[str, Any]) -> dict[str, str]:
    headers = {str(key): str(value) for key, value in (feed.get("headers") or {}).items()}
    for header_name, env_name in (feed.get("header_envs") or {}).items():
        env_value = os.environ.get(str(env_name))
        if env_value:
            headers[str(header_name)] = env_value
    return headers
