from __future__ import annotations

import json
from typing import Any, Iterable


def format_message(message: dict[str, Any]) -> str:
    sequence = message.get("sequence", "?")
    timestamp = message.get("timestamp", "")
    sender = message.get("sender", "unknown")
    content = message.get("content", "")
    return f"{sequence:>4}  {timestamp}  {sender}: {content}"


def format_messages(messages: Iterable[dict[str, Any]], *, as_json: bool = False) -> str:
    items = list(messages)
    if as_json:
        return json.dumps(items, indent=2, sort_keys=True)
    if not items:
        return "No messages."
    return "\n".join(format_message(message) for message in items)


def format_verify(result: dict[str, Any], *, as_json: bool = False) -> str:
    if as_json:
        return json.dumps(result, indent=2, sort_keys=True)
    valid = bool(result.get("valid"))
    status = "valid" if valid else "invalid"
    lines = [
        f"Room: {result.get('room', 'unknown')}",
        f"Status: {status}",
        f"Checked: {result.get('checked', 0)}",
        f"Head hash: {result.get('head_hash', '')}",
    ]
    errors = result.get("errors") or []
    if errors:
        lines.append("Errors:")
        for error in errors:
            lines.append(
                "  "
                + f"sequence {error.get('sequence')}: {error.get('field')} "
                + f"expected {error.get('expected')} actual {error.get('actual')}"
            )
    return "\n".join(lines)
