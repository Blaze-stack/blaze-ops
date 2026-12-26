from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class MarketRecord:
    source: str
    symbol: str
    timestamp: str
    interval: str = "snapshot"
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float | None = None
    price: float | None = None
    volume: float | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def value(self, field_name: str) -> float | str | None:
        if field_name == "close_or_price":
            return self.close if self.close is not None else self.price
        if hasattr(self, field_name):
            return getattr(self, field_name)
        return None

    def public_market(self) -> dict[str, Any]:
        return {
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "price": self.price,
            "volume": self.volume,
        }

    def to_dict(self, include_raw: bool = True) -> dict[str, Any]:
        payload = asdict(self)
        if not include_raw:
            payload.pop("raw", None)
        return payload


@dataclass(frozen=True)
class OutputResult:
    output_type: str
    status: str
    detail: str = ""
