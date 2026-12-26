from __future__ import annotations

from statistics import fmean
from typing import Any

from .models import MarketRecord


def calculate_indicators(records: list[MarketRecord], settings: dict[str, Any] | None = None) -> dict[str, float]:
    settings = settings or {}
    values = close_values(records)
    output: dict[str, float] = {}
    for window in settings.get("sma_windows", []):
        value = simple_moving_average(values, int(window))
        if value is not None:
            output[f"sma_{int(window)}"] = _round(value)
    for window in settings.get("ema_windows", []):
        value = exponential_moving_average(values, int(window))
        if value is not None:
            output[f"ema_{int(window)}"] = _round(value)
    for window in settings.get("rsi_windows", []):
        value = relative_strength_index(values, int(window))
        if value is not None:
            output[f"rsi_{int(window)}"] = _round(value)
    return output


def close_values(records: list[MarketRecord]) -> list[float]:
    values: list[float] = []
    for record in records:
        value = record.close if record.close is not None else record.price
        if value is not None:
            values.append(float(value))
    return values


def simple_moving_average(values: list[float], window: int) -> float | None:
    if window <= 0 or len(values) < window:
        return None
    return fmean(values[-window:])


def exponential_moving_average(values: list[float], window: int) -> float | None:
    if window <= 0 or len(values) < window:
        return None
    multiplier = 2 / (window + 1)
    ema = values[0]
    for value in values[1:]:
        ema = (value - ema) * multiplier + ema
    return ema


def relative_strength_index(values: list[float], window: int = 14) -> float | None:
    if window <= 0 or len(values) <= window:
        return None
    changes = [values[index] - values[index - 1] for index in range(1, len(values))]
    recent = changes[-window:]
    gains = [change for change in recent if change > 0]
    losses = [-change for change in recent if change < 0]
    average_gain = fmean(gains) if gains else 0.0
    average_loss = fmean(losses) if losses else 0.0
    if average_loss == 0:
        return 100.0 if average_gain > 0 else 50.0
    relative_strength = average_gain / average_loss
    return 100 - (100 / (1 + relative_strength))


def _round(value: float) -> float:
    return round(float(value), 6)
