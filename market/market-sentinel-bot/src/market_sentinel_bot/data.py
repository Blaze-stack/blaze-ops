from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

import requests

from .models import Candle


def load_candles(source: str, source_type: str = "auto", timeout_seconds: int = 20) -> list[Candle]:
    resolved_type = detect_source_type(source, source_type)
    if resolved_type == "http":
        response = requests.get(source, timeout=timeout_seconds)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "")
        return parse_candles(response.text, content_type=content_type)
    if resolved_type == "csv":
        return parse_csv(Path(source).read_text(encoding="utf-8"))
    if resolved_type == "json":
        return parse_json(Path(source).read_text(encoding="utf-8"))
    raise ValueError(f"unsupported source type: {source_type}")


def detect_source_type(source: str, source_type: str) -> str:
    if source_type != "auto":
        return "http" if source_type in {"url", "http", "https"} else source_type
    if source.startswith(("http://", "https://")):
        return "http"
    suffix = Path(source).suffix.lower()
    if suffix == ".csv":
        return "csv"
    if suffix == ".json":
        return "json"
    raise ValueError(f"cannot infer source type for {source!r}")


def parse_candles(text: str, content_type: str = "") -> list[Candle]:
    stripped = text.lstrip()
    if "json" in content_type or stripped.startswith(("{", "[")):
        return parse_json(text)
    return parse_csv(text)


def parse_csv(text: str) -> list[Candle]:
    rows = csv.DictReader(io.StringIO(text))
    candles = [Candle.from_mapping(row) for row in rows]
    return sorted(candles, key=lambda candle: candle.timestamp)


def parse_json(text: str) -> list[Candle]:
    payload = json.loads(text)
    if isinstance(payload, dict):
        rows: Any = payload.get("candles") or payload.get("data") or payload.get("results")
    else:
        rows = payload
    if not isinstance(rows, list):
        raise ValueError("JSON candle payload must be a list or contain candles/data/results")
    candles = [Candle.from_mapping(row) for row in rows]
    return sorted(candles, key=lambda candle: candle.timestamp)
