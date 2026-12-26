from __future__ import annotations

import json
from typing import Any

from .services import ServiceResult

MAX_DISCORD_CONTENT = 1900


def compact_json(data: Any, max_chars: int = 1200) -> str:
    text = json.dumps(data, indent=2, sort_keys=True, default=str)
    if len(text) <= max_chars:
        return text
    return f"{text[: max_chars - 20]}\n... truncated ..."


def format_service_result(result: ServiceResult) -> str:
    if not result.configured:
        return f"{result.service}: not configured"
    if not result.ok:
        detail = result.error or "request failed"
        status = f" HTTP {result.status_code}" if result.status_code else ""
        return f"{result.service}: failed{status} - {detail}"
    status = f" HTTP {result.status_code}" if result.status_code else ""
    return f"{result.service}: ok{status}"


def discord_block(title: str, body: str) -> str:
    content = f"**{title}**\n{body}"
    if len(content) <= MAX_DISCORD_CONTENT:
        return content
    return content[: MAX_DISCORD_CONTENT - 18] + "\n... truncated ..."
