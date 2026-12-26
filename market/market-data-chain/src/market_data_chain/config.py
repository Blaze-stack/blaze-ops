from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


class ConfigError(ValueError):
    """Raised when configuration is invalid or unsafe."""


FORBIDDEN_MARKET_DATA_PATH_PARTS = (
    "/orders",
    "/order",
    "/positions",
    "/position",
    "/account",
    "/accounts",
    "/trading",
    "/transfers",
    "/transfer",
    "/withdrawals",
    "/deposits",
)


@dataclass(frozen=True)
class AppConfig:
    database_path: Path
    feeds: list[dict[str, Any]]
    outputs: list[dict[str, Any]]
    alerts: list[dict[str, Any]]
    indicators: dict[str, Any]
    poll_interval_seconds: int
    config_dir: Path


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path).expanduser().resolve()
    with config_path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    if not isinstance(raw, dict):
        raise ConfigError("Config root must be a JSON object.")

    config_dir = config_path.parent
    database_path = _database_path(raw.get("database", {}), config_dir)
    feeds = _require_list(raw, "feeds")
    outputs = _optional_list(raw, "outputs")
    alerts = _optional_list(raw, "alerts")
    indicators = _indicators(raw.get("indicators", {}))
    poll_interval = int(raw.get("poll_interval_seconds", 60))
    if poll_interval < 1:
        raise ConfigError("poll_interval_seconds must be at least 1.")

    for feed in feeds:
        _validate_feed(feed)
    for output in outputs:
        _validate_output(output)
    for alert in alerts:
        _validate_alert(alert)

    return AppConfig(
        database_path=database_path,
        feeds=feeds,
        outputs=outputs,
        alerts=alerts,
        indicators=indicators,
        poll_interval_seconds=poll_interval,
        config_dir=config_dir,
    )


def reject_broker_action_url(url: str) -> None:
    parsed = urlsplit(url)
    path = parsed.path.lower()
    for marker in FORBIDDEN_MARKET_DATA_PATH_PARTS:
        if marker in path:
            raise ConfigError(
                f"Unsafe market-data URL path contains '{marker}'. "
                "This tool records market data only and must not target brokerage action endpoints."
            )


def _database_path(raw_database: Any, config_dir: Path) -> Path:
    if raw_database is None:
        raw_database = {}
    if not isinstance(raw_database, dict):
        raise ConfigError("database must be an object.")
    raw_path = raw_database.get("path", "data/market-data-chain.sqlite3")
    db_path = Path(str(raw_path)).expanduser()
    if not db_path.is_absolute():
        db_path = config_dir / db_path
    return db_path.resolve()


def _require_list(raw: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = raw.get(key)
    if not isinstance(value, list) or not value:
        raise ConfigError(f"{key} must be a non-empty list.")
    if not all(isinstance(item, dict) for item in value):
        raise ConfigError(f"{key} must contain only objects.")
    return value


def _optional_list(raw: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = raw.get(key, [])
    if not isinstance(value, list):
        raise ConfigError(f"{key} must be a list.")
    if not all(isinstance(item, dict) for item in value):
        raise ConfigError(f"{key} must contain only objects.")
    return value


def _indicators(value: Any) -> dict[str, Any]:
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ConfigError("indicators must be an object.")
    clean: dict[str, Any] = {}
    for key in ("sma_windows", "ema_windows", "rsi_windows"):
        windows = value.get(key, [])
        if not isinstance(windows, list):
            raise ConfigError(f"indicators.{key} must be a list.")
        clean[key] = [int(window) for window in windows if int(window) > 0]
    return clean


def _validate_feed(feed: dict[str, Any]) -> None:
    name = feed.get("name")
    if not name or not isinstance(name, str):
        raise ConfigError("Every feed requires a string name.")
    feed_type = feed.get("type")
    if feed_type not in {"http_json", "http_csv", "alpaca_bars"}:
        raise ConfigError(f"Unsupported feed type for {name}: {feed_type}")
    if feed_type in {"http_json", "http_csv"}:
        url = feed.get("url")
        if not url or not isinstance(url, str):
            raise ConfigError(f"Feed {name} requires url.")
        reject_broker_action_url(url)
    if feed_type == "alpaca_bars":
        base_url = str(feed.get("base_url", "https://data.alpaca.markets"))
        endpoint = str(feed.get("endpoint", "/v2/stocks/bars"))
        reject_broker_action_url(base_url + endpoint)
        symbols = feed.get("symbols")
        if not isinstance(symbols, list) or not symbols:
            raise ConfigError(f"Feed {name} requires a non-empty symbols list.")
        if not feed.get("api_key_env") or not feed.get("secret_key_env"):
            raise ConfigError(f"Feed {name} requires api_key_env and secret_key_env.")


def _validate_output(output: dict[str, Any]) -> None:
    output_type = output.get("type")
    if output_type not in {"chainlog", "discord", "stdout"}:
        raise ConfigError(f"Unsupported output type: {output_type}")
    if not bool(output.get("enabled", True)):
        return
    if output_type == "chainlog":
        url = output.get("url")
        if not url or not isinstance(url, str):
            raise ConfigError("Enabled Chainlog output requires url.")
    if output_type == "discord":
        if not output.get("webhook_url_env") and not output.get("webhook_url"):
            raise ConfigError("Enabled Discord output requires webhook_url_env or webhook_url.")


def _validate_alert(alert: dict[str, Any]) -> None:
    if not alert.get("name"):
        raise ConfigError("Every alert requires a name.")
    if not alert.get("field"):
        raise ConfigError(f"Alert {alert.get('name')} requires field.")
    if alert.get("operator") not in {">", ">=", "<", "<=", "==", "!=", "crosses_above", "crosses_below"}:
        raise ConfigError(f"Alert {alert.get('name')} has unsupported operator.")
    if "threshold" not in alert:
        raise ConfigError(f"Alert {alert.get('name')} requires threshold.")
