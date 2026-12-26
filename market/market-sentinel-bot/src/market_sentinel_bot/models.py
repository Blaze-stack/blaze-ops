from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


DISCLAIMER = (
    "Market Sentinel Bot is for alerts and paper trading only. "
    "It does not place live trades and is not financial advice."
)


@dataclass(frozen=True)
class Candle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None

    @classmethod
    def from_mapping(cls, row: dict[str, Any]) -> "Candle":
        normalized = {str(k).strip().lower(): v for k, v in row.items()}
        timestamp_value = (
            normalized.get("timestamp")
            or normalized.get("time")
            or normalized.get("date")
            or normalized.get("datetime")
        )
        if timestamp_value is None:
            raise ValueError("candle row is missing timestamp/time/date")

        return cls(
            timestamp=parse_datetime(timestamp_value),
            open=parse_float(normalized["open"], "open"),
            high=parse_float(normalized["high"], "high"),
            low=parse_float(normalized["low"], "low"),
            close=parse_float(normalized["close"], "close"),
            volume=parse_optional_float(normalized.get("volume")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
        }


@dataclass(frozen=True)
class Alert:
    symbol: str
    rule_type: str
    severity: str
    message: str
    action: str | None
    price: float
    timestamp: datetime
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "rule_type": self.rule_type,
            "severity": self.severity,
            "message": self.message,
            "action": self.action,
            "price": self.price,
            "timestamp": self.timestamp.isoformat(),
            "details": self.details,
            "disclaimer": DISCLAIMER,
        }


def parse_float(value: Any, field_name: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid {field_name} value: {value!r}") from exc


def parse_optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return parse_float(value, "volume")


def parse_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        parsed = datetime.fromtimestamp(float(value), tz=timezone.utc)
    else:
        text = str(value).strip()
        if text.endswith("Z"):
            text = f"{text[:-1]}+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError as exc:
            raise ValueError(f"invalid timestamp value: {value!r}") from exc

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)
