from __future__ import annotations

import json
import shutil
from typing import Any, Iterable

from .filters import resolve_path
from .verifier import VerificationReport


DEFAULT_EVENT_COLUMNS = ("time", "id", "type", "actor", "hash", "prev")
DEFAULT_MESSAGE_COLUMNS = ("time", "room", "author", "text", "hash")
DEFAULT_ROOM_COLUMNS = ("name", "id", "topic", "member_count")


def render_items(
    title: str,
    items: Iterable[dict[str, Any]],
    *,
    columns: list[str] | tuple[str, ...],
    width: int | None = None,
) -> str:
    rows = list(items)
    actual_width = width or shutil.get_terminal_size((100, 20)).columns
    table = render_table(rows, columns=columns, width=actual_width)
    return f"{title} ({len(rows)})\n{table}"


def render_table(
    rows: list[dict[str, Any]],
    *,
    columns: list[str] | tuple[str, ...],
    width: int = 100,
) -> str:
    if not columns:
        columns = tuple(discover_columns(rows))
    if not rows:
        return "No records."

    normalized = [[format_cell(resolve_path(row, column)) for column in columns] for row in rows]
    max_content_width = max(8, width - (len(columns) * 3) - 1)
    base_width = max(8, max_content_width // max(1, len(columns)))
    col_widths: list[int] = []
    for index, column in enumerate(columns):
        content_width = max([len(str(column))] + [len(row[index]) for row in normalized])
        col_widths.append(min(max(content_width, 6), max(base_width, 12)))

    separator = "+" + "+".join("-" * (size + 2) for size in col_widths) + "+"
    header = "|" + "|".join(f" {truncate(str(column), size):<{size}} " for column, size in zip(columns, col_widths)) + "|"
    body = [
        "|" + "|".join(f" {truncate(value, size):<{size}} " for value, size in zip(row, col_widths)) + "|"
        for row in normalized
    ]
    return "\n".join([separator, header, separator, *body, separator])


def render_verification(report: VerificationReport) -> str:
    lines = [
        "Hash-chain verification",
        f"Status: {'OK' if report.ok else 'FAILED'}",
        f"Records scanned: {report.scanned}",
        f"Continuity checks: {report.checked}",
        f"First hash: {shorten_hash(report.first_hash)}",
        f"Last hash: {shorten_hash(report.last_hash)}",
        f"Duplicates: {len(report.duplicates)}",
        f"Gaps: {len(report.gaps)}",
        f"Records without hash: {len(report.missing_hash_indexes)}",
        f"Records without prev: {len(report.missing_prev_indexes)}",
    ]
    if report.gaps:
        lines.append("")
        lines.append("Gaps")
        for gap in report.gaps[:10]:
            lines.append(
                f"- index {gap.index}: prev={shorten_hash(gap.actual)} expected={shorten_hash(gap.expected)}"
            )
    if report.duplicates:
        lines.append("")
        lines.append("Duplicate hashes")
        for value in report.duplicates[:10]:
            lines.append(f"- {shorten_hash(value)}")
    return "\n".join(lines)


def render_json(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, default=str)


def discover_columns(rows: list[dict[str, Any]]) -> list[str]:
    columns: list[str] = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
            if len(columns) >= 6:
                return columns
    return columns


def format_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    return json.dumps(value, sort_keys=True, default=str)


def truncate(value: str, width: int) -> str:
    if len(value) <= width:
        return value
    if width <= 3:
        return value[:width]
    return value[: max(0, width - 3)] + "..."


def shorten_hash(value: str | None, *, size: int = 12) -> str:
    if not value:
        return "<none>"
    if len(value) <= size:
        return value
    return value[: max(1, size - 3)] + "..."
