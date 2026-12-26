"""Small JSON-schema-like validator for task payloads.

The validator intentionally implements only the subset this package needs:
object shape, required fields, primitive types, arrays, bounds, enum, and
additional property rejection. Keeping it small avoids a runtime dependency
while still giving EdgePower coordinators a stable contract.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .errors import ValidationError

JSON_TYPE_MAP = {
    "array": list,
    "boolean": bool,
    "integer": int,
    "number": (int, float),
    "object": dict,
    "string": str,
}


def validate_payload(schema: Mapping[str, Any], payload: Any, path: str = "$") -> None:
    expected = schema.get("type")
    if expected:
        _validate_type(expected, payload, path)

    if isinstance(payload, Mapping):
        _validate_object(schema, payload, path)
    elif isinstance(payload, list):
        _validate_array(schema, payload, path)
    elif isinstance(payload, str):
        _validate_string(schema, payload, path)
    elif isinstance(payload, (int, float)) and not isinstance(payload, bool):
        _validate_number(schema, payload, path)

    if "enum" in schema and payload not in schema["enum"]:
        raise ValidationError(f"{path} must be one of {schema['enum']!r}")


def _validate_type(expected: str | list[str], value: Any, path: str) -> None:
    allowed = expected if isinstance(expected, list) else [expected]
    for type_name in allowed:
        py_type = JSON_TYPE_MAP.get(type_name)
        if py_type is None:
            raise ValidationError(f"{path} schema has unsupported type {type_name!r}")
        if type_name == "integer":
            if isinstance(value, int) and not isinstance(value, bool):
                return
        elif type_name == "number":
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return
        elif isinstance(value, py_type):
            return
    raise ValidationError(f"{path} must be {expected!r}")


def _validate_object(schema: Mapping[str, Any], value: Mapping[str, Any], path: str) -> None:
    properties = schema.get("properties", {})
    required = schema.get("required", [])
    for key in required:
        if key not in value:
            raise ValidationError(f"{path}.{key} is required")

    if schema.get("additionalProperties") is False:
        allowed = set(properties)
        extras = sorted(set(value) - allowed)
        if extras:
            raise ValidationError(f"{path} has unsupported fields: {', '.join(extras)}")

    for key, child_schema in properties.items():
        if key in value:
            validate_payload(child_schema, value[key], f"{path}.{key}")


def _validate_array(schema: Mapping[str, Any], value: list[Any], path: str) -> None:
    min_items = schema.get("minItems")
    max_items = schema.get("maxItems")
    if min_items is not None and len(value) < min_items:
        raise ValidationError(f"{path} must contain at least {min_items} items")
    if max_items is not None and len(value) > max_items:
        raise ValidationError(f"{path} must contain at most {max_items} items")
    item_schema = schema.get("items")
    if item_schema:
        for index, item in enumerate(value):
            validate_payload(item_schema, item, f"{path}[{index}]")


def _validate_string(schema: Mapping[str, Any], value: str, path: str) -> None:
    min_length = schema.get("minLength")
    max_length = schema.get("maxLength")
    if min_length is not None and len(value) < min_length:
        raise ValidationError(f"{path} must be at least {min_length} characters")
    if max_length is not None and len(value) > max_length:
        raise ValidationError(f"{path} must be at most {max_length} characters")


def _validate_number(schema: Mapping[str, Any], value: int | float, path: str) -> None:
    minimum = schema.get("minimum")
    maximum = schema.get("maximum")
    if minimum is not None and value < minimum:
        raise ValidationError(f"{path} must be >= {minimum}")
    if maximum is not None and value > maximum:
        raise ValidationError(f"{path} must be <= {maximum}")
