from __future__ import annotations

from .config import WatchRule
from .models import Alert, Candle


def evaluate_rules(symbol: str, candles: list[Candle], rules: list[WatchRule]) -> list[Alert]:
    if len(candles) < 2:
        return []
    alerts: list[Alert] = []
    for rule in rules:
        if rule.type == "sma_crossover":
            alert = evaluate_sma_crossover(symbol, candles, rule)
        elif rule.type == "percent_move":
            alert = evaluate_percent_move(symbol, candles, rule)
        elif rule.type == "volume_spike":
            alert = evaluate_volume_spike(symbol, candles, rule)
        else:
            alert = None
        if alert:
            alerts.append(alert)
    return alerts


def evaluate_sma_crossover(symbol: str, candles: list[Candle], rule: WatchRule) -> Alert | None:
    short_window = int(rule.params.get("short_window", 5))
    long_window = int(rule.params.get("long_window", 20))
    if short_window <= 0 or long_window <= 0 or short_window >= long_window:
        raise ValueError("sma_crossover requires 0 < short_window < long_window")
    if len(candles) < long_window + 1:
        return None

    previous_short = sma(candles[-short_window - 1 : -1])
    previous_long = sma(candles[-long_window - 1 : -1])
    current_short = sma(candles[-short_window:])
    current_long = sma(candles[-long_window:])
    latest = candles[-1]

    if previous_short <= previous_long and current_short > current_long:
        action = str(rule.params.get("action", "buy")).lower()
        direction = "bullish"
    elif previous_short >= previous_long and current_short < current_long:
        action = str(rule.params.get("action", "sell")).lower()
        direction = "bearish"
    else:
        return None

    return Alert(
        symbol=symbol,
        rule_type=rule.type,
        severity=str(rule.params.get("severity", "info")),
        message=f"{symbol} {direction} SMA crossover: {short_window} over {long_window}",
        action=action if action in {"buy", "sell"} else None,
        price=latest.close,
        timestamp=latest.timestamp,
        details={
            "short_window": short_window,
            "long_window": long_window,
            "previous_short_sma": previous_short,
            "previous_long_sma": previous_long,
            "current_short_sma": current_short,
            "current_long_sma": current_long,
        },
    )


def evaluate_percent_move(symbol: str, candles: list[Candle], rule: WatchRule) -> Alert | None:
    window = int(rule.params.get("window", 2))
    threshold = abs(float(rule.params.get("threshold_percent", 3.0)))
    if window < 2 or len(candles) < window:
        return None
    start = candles[-window].close
    latest = candles[-1]
    if start == 0:
        return None
    percent = ((latest.close - start) / start) * 100
    if abs(percent) < threshold:
        return None
    default_action = "buy" if percent > 0 else "sell"
    action = str(rule.params.get("action", default_action)).lower()
    return Alert(
        symbol=symbol,
        rule_type=rule.type,
        severity=str(rule.params.get("severity", "warning")),
        message=f"{symbol} moved {percent:.2f}% over {window} candles",
        action=action if action in {"buy", "sell"} else None,
        price=latest.close,
        timestamp=latest.timestamp,
        details={"window": window, "threshold_percent": threshold, "actual_percent": percent},
    )


def evaluate_volume_spike(symbol: str, candles: list[Candle], rule: WatchRule) -> Alert | None:
    window = int(rule.params.get("window", 20))
    multiplier = float(rule.params.get("multiplier", 2.0))
    if window < 1 or len(candles) < window + 1:
        return None
    latest = candles[-1]
    if latest.volume is None:
        return None
    baseline_volumes = [candle.volume for candle in candles[-window - 1 : -1] if candle.volume is not None]
    if len(baseline_volumes) < window:
        return None
    average_volume = sum(baseline_volumes) / len(baseline_volumes)
    if average_volume <= 0 or latest.volume < average_volume * multiplier:
        return None
    return Alert(
        symbol=symbol,
        rule_type=rule.type,
        severity=str(rule.params.get("severity", "warning")),
        message=f"{symbol} volume spike: {latest.volume:.0f} vs {average_volume:.0f} average",
        action=str(rule.params.get("action")).lower() if rule.params.get("action") in {"buy", "sell"} else None,
        price=latest.close,
        timestamp=latest.timestamp,
        details={"window": window, "multiplier": multiplier, "average_volume": average_volume, "actual_volume": latest.volume},
    )


def sma(candles: list[Candle]) -> float:
    if not candles:
        raise ValueError("cannot compute SMA over no candles")
    return sum(candle.close for candle in candles) / len(candles)
