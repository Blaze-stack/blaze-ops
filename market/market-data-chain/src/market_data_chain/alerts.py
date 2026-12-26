from __future__ import annotations

from typing import Any

from .models import MarketRecord


class AlertError(ValueError):
    """Raised for invalid alert evaluation inputs."""


def evaluate_alerts(
    record: MarketRecord,
    previous_record: MarketRecord | None,
    indicators: dict[str, float],
    rules: list[dict[str, Any]],
    previous_indicators: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    previous_indicators = previous_indicators or {}
    fired: list[dict[str, Any]] = []
    for rule in rules:
        if not _rule_matches_record(rule, record):
            continue
        current_value = resolve_value(record, indicators, str(rule["field"]))
        if current_value is None:
            continue
        previous_value = (
            resolve_value(previous_record, previous_indicators, str(rule["field"]))
            if previous_record is not None
            else None
        )
        if _compare(float(current_value), previous_value, str(rule["operator"]), float(rule["threshold"])):
            fired.append(_alert_payload(rule, record, float(current_value)))
    return fired


def resolve_value(record: MarketRecord | None, indicators: dict[str, float], field: str) -> float | None:
    if record is None:
        return None
    if field.startswith("indicator."):
        indicator_name = field.split(".", 1)[1]
        value = indicators.get(indicator_name)
        return float(value) if value is not None else None
    value = record.value(field)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise AlertError(f"Alert field is not numeric: {field}") from exc


def _rule_matches_record(rule: dict[str, Any], record: MarketRecord) -> bool:
    symbol = rule.get("symbol")
    source = rule.get("source")
    if symbol and str(symbol).upper() != record.symbol:
        return False
    if source and str(source) != record.source:
        return False
    return True


def _compare(current: float, previous: float | None, operator: str, threshold: float) -> bool:
    if operator == ">":
        return current > threshold
    if operator == ">=":
        return current >= threshold
    if operator == "<":
        return current < threshold
    if operator == "<=":
        return current <= threshold
    if operator == "==":
        return current == threshold
    if operator == "!=":
        return current != threshold
    if operator == "crosses_above":
        return previous is not None and float(previous) <= threshold < current
    if operator == "crosses_below":
        return previous is not None and float(previous) >= threshold > current
    raise AlertError(f"Unsupported alert operator: {operator}")


def _alert_payload(rule: dict[str, Any], record: MarketRecord, value: float) -> dict[str, Any]:
    threshold = float(rule["threshold"])
    operator = str(rule["operator"])
    message_template = str(rule.get("message") or "{symbol} {field} {operator} {threshold}")
    message = message_template.format(
        symbol=record.symbol,
        source=record.source,
        field=rule["field"],
        operator=operator,
        threshold=threshold,
        value=value,
    )
    return {
        "name": str(rule["name"]),
        "severity": str(rule.get("severity", "info")),
        "field": str(rule["field"]),
        "operator": operator,
        "threshold": threshold,
        "value": value,
        "message": message,
    }
