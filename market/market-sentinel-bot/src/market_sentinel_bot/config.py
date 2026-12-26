from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class WatchRule:
    type: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class WatchItem:
    symbol: str
    source: str
    source_type: str = "auto"
    rules: list[WatchRule] = field(default_factory=list)


@dataclass(frozen=True)
class BotConfig:
    interval_seconds: int = 60
    ledger_path: str = "market_sentinel.sqlite"
    position_size: float = 1.0
    watchlist: list[WatchItem] = field(default_factory=list)


def load_config(path: str | Path) -> BotConfig:
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"config file not found: {config_path}")

    raw_text = config_path.read_text(encoding="utf-8")
    if config_path.suffix.lower() == ".json":
        data = json.loads(raw_text)
    else:
        data = yaml.safe_load(raw_text)

    if not isinstance(data, dict):
        raise ValueError("config root must be a mapping")

    watchlist = []
    for item in data.get("watchlist", []):
        if not isinstance(item, dict):
            raise ValueError("watchlist entries must be mappings")
        rules = [
            WatchRule(type=str(rule["type"]), params={k: v for k, v in rule.items() if k != "type"})
            for rule in item.get("rules", [])
        ]
        watchlist.append(
            WatchItem(
                symbol=str(item["symbol"]).upper(),
                source=str(item["source"]),
                source_type=str(item.get("source_type", "auto")).lower(),
                rules=rules,
            )
        )

    return BotConfig(
        interval_seconds=int(data.get("interval_seconds", 60)),
        ledger_path=str(data.get("ledger_path", "market_sentinel.sqlite")),
        position_size=float(data.get("position_size", 1.0)),
        watchlist=watchlist,
    )
