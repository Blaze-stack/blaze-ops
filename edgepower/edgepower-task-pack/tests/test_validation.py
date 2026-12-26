from __future__ import annotations

import unittest

from edgepower_task_pack.errors import ValidationError
from edgepower_task_pack.validation import validate_payload


class TestValidation(unittest.TestCase):
    def test_rejects_boolean_as_integer(self) -> None:
        with self.assertRaises(ValidationError):
            validate_payload({"type": "integer"}, True)

    def test_rejects_additional_properties(self) -> None:
        schema = {
            "type": "object",
            "required": ["name"],
            "additionalProperties": False,
            "properties": {"name": {"type": "string"}},
        }
        with self.assertRaises(ValidationError):
            validate_payload(schema, {"name": "ok", "extra": "no"})

    def test_validates_nested_arrays(self) -> None:
        schema = {"type": "array", "items": {"type": "object"}, "maxItems": 2}
        validate_payload(schema, [{"a": 1}, {"b": 2}])
        with self.assertRaises(ValidationError):
            validate_payload(schema, [{"a": 1}, {"b": 2}, {"c": 3}])


if __name__ == "__main__":
    unittest.main()
