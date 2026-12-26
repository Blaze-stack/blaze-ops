from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from .config import RedactionConfig


@dataclass(frozen=True)
class RedactionResult:
    text: str
    matched_patterns: tuple[str, ...]
    count: int
    truncated: bool = False


class Redactor:
    def __init__(self, config: RedactionConfig) -> None:
        self.max_message_chars = config.max_message_chars
        self._patterns = tuple(
            (pattern.name, re.compile(pattern.pattern), pattern.replacement)
            for pattern in config.patterns
        )

    def redact_text(self, value: str) -> RedactionResult:
        text = value
        matched: list[str] = []
        total = 0
        for name, pattern, replacement in self._patterns:
            text, count = pattern.subn(replacement, text)
            if count:
                matched.append(name)
                total += count

        truncated = False
        if len(text) > self.max_message_chars:
            text = text[: self.max_message_chars].rstrip() + "... [TRUNCATED]"
            truncated = True

        return RedactionResult(
            text=text,
            matched_patterns=tuple(dict.fromkeys(matched)),
            count=total,
            truncated=truncated,
        )

    def redact_value(self, value: Any) -> Any:
        if isinstance(value, str):
            return self.redact_text(value).text
        if isinstance(value, list):
            return [self.redact_value(item) for item in value]
        if isinstance(value, dict):
            return {str(key): self.redact_value(child) for key, child in value.items()}
        return value

