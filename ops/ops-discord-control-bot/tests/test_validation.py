import pytest

from ops_discord_control_bot.validation import (
    validate_edgepower_job,
    validate_mesh_message,
    validate_room,
)


def test_edgepower_payload_must_be_json_object() -> None:
    assert validate_edgepower_job("sha256", '{"data":"hello"}') == {"data": "hello"}

    with pytest.raises(ValueError, match="JSON object"):
        validate_edgepower_job("sha256", '["hello"]')

    with pytest.raises(ValueError, match="valid JSON"):
        validate_edgepower_job("sha256", "{")


def test_edgepower_kind_allowlist() -> None:
    with pytest.raises(ValueError, match="kind must be one of"):
        validate_edgepower_job("shell", "{}")


def test_mesh_validation() -> None:
    assert validate_room("general-1") == "general-1"
    assert validate_mesh_message(" hello ") == "hello"

    with pytest.raises(ValueError, match="room"):
        validate_room("../bad")

    with pytest.raises(ValueError, match="empty"):
        validate_mesh_message(" ")
