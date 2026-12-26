from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .models import MarketRecord


class NormalizationError(ValueError):
    """Raised when a raw feed row cannot be normalized."""


DEFAULT_MAPPING = {
    "symbol": "symbol",
    "timestamp": "timestamp",
    "open": "open",
    "high": "high",
    "low": "low",
    "close": "close",
    "price": "price",
    "volume": "volume",
}


def normalize_records(
    rows: list[dict[str, Any]],
    mapping: dict[str, str] | None,
    source: str,
    interval: str = "snapshot",
) -> list[MarketRecord]:
    return [normalize_record(row, mapping, source=source, interval=interval) for row in rows]


def normalize_record(
    row: dict[str, Any],
    mapping: dict[str, str] | None,
    source: str,
    interval: str = "snapshot",
) -> MarketRecord:
    if not isinstance(row, dict):
        raise NormalizationError("Feed row must be an object.")
    field_map = {**DEFAULT_MAPPING, **(mapping or {})}
    symbol = _get_mapped(row, field_map, "symbol")
    if symbol is None or str(symbol).strip() == "":
        raise NormalizationError("Normalized row is missing symbol.")
    timestamp_value = _get_mapped(row, field_map, "timestamp")
    if timestamp_value is None:
        raise NormalizationError(f"Normalized row for {symbol} is missing timestamp.")

    close_value = _parse_float(_get_mapped(row, field_map, "close"))
    price_value = _parse_float(_get_mapped(row, field_map, "price"))
    if close_value is None and price_value is not None:
        close_value = price_value
    if price_value is None and close_value is not None:
        price_value = close_value
    if close_value is None and price_value is None:
        raise NormalizationError(f"Normalized row for {symbol} requires close or price.")

    return MarketRecord(
        source=str(source),
        symbol=str(symbol).strip().upper(),
        timestamp=parse_timestamp(timestamp_value),
        interval=str(interval or "snapshot"),
        open=_parse_float(_get_mapped(row, field_map, "open")),
        high=_parse_float(_get_mapped(row, field_map, "high")),
        low=_parse_float(_get_mapped(row, field_map, "low")),
        close=close_value,
        price=price_value,
        volume=_parse_float(_get_mapped(row, field_map, "volume")),
        raw=dict(row),
    )


def parse_timestamp(value: Any) -> str:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, (int, float)):
        timestamp = float(value)
        if timestamp > 10_000_000_000:
            timestamp = timestamp / 1000
        dt = datetime.fromtimestamp(timestamp, tz=timezone.utc)
    else:
        text = str(value).strip()
        if not text:
            raise NormalizationError("Timestamp cannot be blank.")
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError as exc:
            raise NormalizationError(f"Unsupported timestamp format: {value}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc).replace(microsecond=0)
    return dt.isoformat().replace("+00:00", "Z")


def get_path(value: Any, path: str) -> Any:
    current = value
    for part in path.split("."):
        if part == "":
            continue
        if isinstance(current, list):
            try:
                current = current[int(part)]
            except (ValueError, IndexError) as exc:
                raise KeyError(path) from exc
        elif isinstance(current, dict):
            if part not in current:
                raise KeyError(path)
            current = current[part]
        else:
            raise KeyError(path)
    return current


def _get_mapped(row: dict[str, Any], mapping: dict[str, str], field_name: str) -> Any:
    path = mapping.get(field_name)
    if not path:
        return None
    try:
        return get_path(row, str(path))
    except KeyError:
        return None


def _parse_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    try:
        return float(text.replace(",", ""))
    except ValueError as exc:
        raise NormalizationError(f"Cannot parse numeric value: {value}") from exc
