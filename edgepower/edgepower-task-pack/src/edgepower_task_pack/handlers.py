"""Allowlisted task handlers."""

from __future__ import annotations

import csv
import hashlib
import json
import mimetypes
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .errors import TaskExecutionError, ValidationError

MAX_TEXT_BYTES = 1_000_000
MAX_FILE_BYTES = 50_000_000
MAX_CSV_BYTES = 5_000_000
MAX_CSV_ROWS = 10_000
MAX_CSV_COLUMNS = 200
MAX_HTTP_BYTES = 262_144
MAX_HTTP_TIMEOUT_SECONDS = 10.0
MAX_SLEEP_SECONDS = 30.0


@dataclass(frozen=True)
class HandlerSpec:
    name: str
    schema: dict[str, Any]
    handler: Any


def sha256(payload: dict[str, Any]) -> dict[str, Any]:
    text = payload["text"]
    data = _encode_text(text)
    return {
        "algorithm": "sha256",
        "encoding": "utf-8",
        "bytes": len(data),
        "digest": hashlib.sha256(data).hexdigest(),
    }


def checksum(payload: dict[str, Any]) -> dict[str, Any]:
    algorithm = payload.get("algorithm", "sha256")
    base_dir = Path(payload["base_dir"]).expanduser().resolve()
    requested = Path(payload["path"])
    target = (base_dir / requested).resolve() if not requested.is_absolute() else requested.resolve()

    _require_contained(base_dir, target)
    if not target.is_file():
        raise TaskExecutionError("path must point to a regular file under base_dir")

    size = target.stat().st_size
    max_bytes = payload.get("max_bytes", MAX_FILE_BYTES)
    if size > max_bytes:
        raise TaskExecutionError(f"file is {size} bytes, above max_bytes {max_bytes}")

    digest = hashlib.new(algorithm)
    with target.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)

    return {
        "algorithm": algorithm,
        "bytes": size,
        "digest": digest.hexdigest(),
        "path": str(target),
    }


def json_transform(payload: dict[str, Any]) -> dict[str, Any]:
    records = payload["records"]
    fields = payload["fields"]
    rename = payload.get("rename", {})

    transformed = []
    for record in records:
        output = {}
        for field in fields:
            if field in record:
                output[rename.get(field, field)] = record[field]
        transformed.append(output)

    return {"records": transformed, "count": len(transformed)}


def csv_profile(payload: dict[str, Any]) -> dict[str, Any]:
    base_dir = Path(payload["base_dir"]).expanduser().resolve()
    requested = Path(payload["path"])
    target = (base_dir / requested).resolve() if not requested.is_absolute() else requested.resolve()
    _require_contained(base_dir, target)
    if not target.is_file():
        raise TaskExecutionError("path must point to a CSV file under base_dir")

    size = target.stat().st_size
    max_bytes = payload.get("max_bytes", MAX_CSV_BYTES)
    if size > max_bytes:
        raise TaskExecutionError(f"CSV is {size} bytes, above max_bytes {max_bytes}")

    with target.open("r", encoding=payload.get("encoding", "utf-8"), newline="") as handle:
        reader = csv.reader(handle)
        try:
            header = next(reader)
        except StopIteration:
            return {"path": str(target), "bytes": size, "rows": 0, "columns": 0, "headers": []}

        if len(header) > MAX_CSV_COLUMNS:
            raise TaskExecutionError(f"CSV has more than {MAX_CSV_COLUMNS} columns")

        row_count = 0
        empty_rows = 0
        non_empty_by_column = [0 for _ in header]
        max_lengths = [0 for _ in header]
        for row in reader:
            row_count += 1
            if row_count > MAX_CSV_ROWS:
                raise TaskExecutionError(f"CSV has more than {MAX_CSV_ROWS} data rows")
            if not any(cell.strip() for cell in row):
                empty_rows += 1
            padded = row[: len(header)] + [""] * max(0, len(header) - len(row))
            for index, cell in enumerate(padded[: len(header)]):
                if cell != "":
                    non_empty_by_column[index] += 1
                max_lengths[index] = max(max_lengths[index], len(cell))

    columns = [
        {"name": name, "non_empty": non_empty_by_column[index], "max_length": max_lengths[index]}
        for index, name in enumerate(header)
    ]
    return {
        "path": str(target),
        "bytes": size,
        "rows": row_count,
        "columns": len(header),
        "empty_rows": empty_rows,
        "headers": header,
        "column_stats": columns,
    }


def http_probe(payload: dict[str, Any]) -> dict[str, Any]:
    url = payload["url"]
    timeout = payload.get("timeout_seconds", 3.0)
    max_bytes = payload.get("max_bytes", MAX_HTTP_BYTES)
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValidationError("url must use http or https")
    if parsed.username or parsed.password:
        raise ValidationError("url must not include credentials")

    request = Request(url, headers={"User-Agent": "edgepower-task-pack/0.1"}, method="GET")
    started = time.monotonic()
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read(max_bytes + 1)
            limited = len(body) > max_bytes
            body = body[:max_bytes]
            headers = dict(response.headers.items())
            status = response.status
            reason = response.reason
            final_url = response.geturl()
    except HTTPError as exc:
        body = exc.read(max_bytes + 1)
        limited = len(body) > max_bytes
        body = body[:max_bytes]
        headers = dict(exc.headers.items()) if exc.headers else {}
        status = exc.code
        reason = exc.reason
        final_url = exc.geturl()
    except URLError as exc:
        raise TaskExecutionError(f"http probe failed: {exc.reason}") from exc
    elapsed_ms = round((time.monotonic() - started) * 1000, 2)

    return {
        "url": final_url,
        "status": status,
        "reason": reason,
        "elapsed_ms": elapsed_ms,
        "content_type": headers.get("Content-Type"),
        "content_length": _parse_content_length(headers.get("Content-Length")),
        "sample_bytes": len(body),
        "body_truncated": limited,
        "body_sha256": hashlib.sha256(body).hexdigest(),
        "headers": _safe_headers(headers),
    }


def sleep(payload: dict[str, Any]) -> dict[str, Any]:
    seconds = payload["seconds"]
    started = time.monotonic()
    time.sleep(seconds)
    return {"slept_seconds": round(time.monotonic() - started, 3)}


def _encode_text(text: str) -> bytes:
    data = text.encode("utf-8")
    if len(data) > MAX_TEXT_BYTES:
        raise TaskExecutionError(f"text is above {MAX_TEXT_BYTES} bytes")
    return data


def _require_contained(base_dir: Path, target: Path) -> None:
    try:
        target.relative_to(base_dir)
    except ValueError as exc:
        raise ValidationError("path must stay within base_dir") from exc


def _parse_content_length(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _safe_headers(headers: dict[str, str]) -> dict[str, str]:
    allowed = {
        "cache-control",
        "content-encoding",
        "content-language",
        "content-length",
        "content-type",
        "date",
        "etag",
        "expires",
        "last-modified",
        "server",
    }
    return {key: value for key, value in headers.items() if key.lower() in allowed}


TASKS: dict[str, HandlerSpec] = {
    "sha256": HandlerSpec(
        name="sha256",
        handler=sha256,
        schema={
            "type": "object",
            "required": ["text"],
            "additionalProperties": False,
            "properties": {"text": {"type": "string", "maxLength": MAX_TEXT_BYTES}},
        },
    ),
    "checksum": HandlerSpec(
        name="checksum",
        handler=checksum,
        schema={
            "type": "object",
            "required": ["base_dir", "path"],
            "additionalProperties": False,
            "properties": {
                "base_dir": {"type": "string", "minLength": 1},
                "path": {"type": "string", "minLength": 1},
                "algorithm": {"type": "string", "enum": ["sha256", "sha1", "md5"]},
                "max_bytes": {"type": "integer", "minimum": 1, "maximum": MAX_FILE_BYTES},
            },
        },
    ),
    "json_transform": HandlerSpec(
        name="json_transform",
        handler=json_transform,
        schema={
            "type": "object",
            "required": ["records", "fields"],
            "additionalProperties": False,
            "properties": {
                "records": {
                    "type": "array",
                    "maxItems": 10_000,
                    "items": {"type": "object"},
                },
                "fields": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 200,
                    "items": {"type": "string", "minLength": 1},
                },
                "rename": {"type": "object"},
            },
        },
    ),
    "csv_profile": HandlerSpec(
        name="csv_profile",
        handler=csv_profile,
        schema={
            "type": "object",
            "required": ["base_dir", "path"],
            "additionalProperties": False,
            "properties": {
                "base_dir": {"type": "string", "minLength": 1},
                "path": {"type": "string", "minLength": 1},
                "encoding": {"type": "string", "enum": ["utf-8", "utf-8-sig"]},
                "max_bytes": {"type": "integer", "minimum": 1, "maximum": MAX_CSV_BYTES},
            },
        },
    ),
    "http_probe": HandlerSpec(
        name="http_probe",
        handler=http_probe,
        schema={
            "type": "object",
            "required": ["url"],
            "additionalProperties": False,
            "properties": {
                "url": {"type": "string", "minLength": 1, "maxLength": 2048},
                "timeout_seconds": {
                    "type": "number",
                    "minimum": 0.1,
                    "maximum": MAX_HTTP_TIMEOUT_SECONDS,
                },
                "max_bytes": {"type": "integer", "minimum": 0, "maximum": MAX_HTTP_BYTES},
            },
        },
    ),
    "sleep": HandlerSpec(
        name="sleep",
        handler=sleep,
        schema={
            "type": "object",
            "required": ["seconds"],
            "additionalProperties": False,
            "properties": {
                "seconds": {"type": "number", "minimum": 0, "maximum": MAX_SLEEP_SECONDS}
            },
        },
    ),
}


def detect_media_type(path: str) -> str | None:
    return mimetypes.guess_type(path)[0]
