from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Iterable


TIME_KEYS = ("timestamp", "time", "created_at", "createdAt", "updated_at", "updatedAt", "ts")


def filter_items(
    items: Iterable[dict[str, Any]],
    *,
    query: str | None = None,
    fields: list[str] | None = None,
    since: str | None = None,
    until: str | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    since_dt = parse_time(since) if since else None
    until_dt = parse_time(until) if until else None
    matched: list[dict[str, Any]] = []

    for item in items:
        if query and not matches_query(item, query, fields=fields):
            continue
        if since_dt or until_dt:
            item_dt = item_time(item)
            if item_dt is None:
                continue
            if since_dt and item_dt < since_dt:
                continue
            if until_dt and item_dt > until_dt:
                continue
        matched.append(item)
        if limit is not None and len(matched) >= limit:
            break

    return matched


def matches_query(item: dict[str, Any], query: str, *, fields: list[str] | None = None) -> bool:
    needle = query.casefold()
    if fields:
        haystack_parts = [stringify(resolve_path(item, field)) for field in fields]
        haystack = " ".join(haystack_parts)
    else:
        haystack = json.dumps(item, sort_keys=True, default=str)
    return needle in haystack.casefold()


def resolve_path(item: dict[str, Any], path: str) -> Any:
    value: Any = item
    for part in path.split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        else:
            return None
    return value


def item_time(item: dict[str, Any]) -> datetime | None:
    for key in TIME_KEYS:
        if key in item:
            return parse_time(item[key])
    return None


def parse_time(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value).astimezone()
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            return datetime.fromisoformat(text)
        except ValueError:
            return None
    return None


def stringify(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True, default=str)
