from mesh_room_bridge.config import RedactionConfig, RedactionPatternConfig
from mesh_room_bridge.redaction import Redactor


def test_redacts_patterns_and_reports_names():
    redactor = Redactor(
        RedactionConfig(
            patterns=(
                RedactionPatternConfig("email", r"[\w.]+@example\.com", "[EMAIL]"),
                RedactionPatternConfig("token", r"Bearer\s+\w+", "Bearer [TOKEN]"),
            ),
            max_message_chars=2000,
        )
    )

    result = redactor.redact_text("Contact a@example.com with Bearer abc123")

    assert result.text == "Contact [EMAIL] with Bearer [TOKEN]"
    assert result.matched_patterns == ("email", "token")
    assert result.count == 2


def test_truncates_after_redaction():
    redactor = Redactor(RedactionConfig(patterns=(), max_message_chars=5))

    result = redactor.redact_text("abcdefgh")

    assert result.text == "abcde... [TRUNCATED]"
    assert result.truncated is True

