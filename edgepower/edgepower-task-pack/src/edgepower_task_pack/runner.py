"""Task dispatch for EdgePower task pack."""

from __future__ import annotations

from typing import Any

from .errors import ValidationError
from .handlers import TASKS
from .validation import validate_payload


def available_tasks() -> list[str]:
    return sorted(TASKS)


def get_schema(task: str) -> dict[str, Any]:
    try:
        return TASKS[task].schema
    except KeyError as exc:
        raise ValidationError(f"unsupported task {task!r}") from exc


def run_task(task: str, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        spec = TASKS[task]
    except KeyError as exc:
        raise ValidationError(f"unsupported task {task!r}") from exc
    validate_payload(spec.schema, payload)
    return {"task": task, "ok": True, "result": spec.handler(payload)}
