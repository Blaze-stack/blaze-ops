from datetime import datetime, timezone

from mesh_room_bridge.clients import IntegrityResult
from mesh_room_bridge.config import MeshRoomConfig, RedactionConfig, RedactionPatternConfig
from mesh_room_bridge.mapping import (
    chainlog_dedupe_keys,
    map_chainlog_event_to_mesh_summary,
    map_mesh_message_to_chainlog_event,
)
from mesh_room_bridge.redaction import Redactor


def redactor():
    return Redactor(
        RedactionConfig(
            patterns=(RedactionPatternConfig("email", r"[\w.]+@example\.com", "[EMAIL]"),),
            max_message_chars=500,
        )
    )


def test_maps_mesh_message_to_public_safe_chainlog_event():
    mapped = map_mesh_message_to_chainlog_event(
        room=MeshRoomConfig(id="ops", name="Ops"),
        message={"id": "m1", "text": "hello a@example.com", "user": {"name": "Ada"}},
        integrity=IntegrityResult("abc123", True, None),
        redactor=redactor(),
        source="bridge",
        observed_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )

    assert mapped.dedupe_keys == ("mesh:ops:id:m1", "mesh:ops:hash:abc123")
    assert mapped.event["public_safe"] is True
    assert mapped.event["message"]["text"] == "hello [EMAIL]"
    assert mapped.event["redactions"]["patterns"] == ["email"]
    assert mapped.event["summary"] == "[Ops] Ada: hello [EMAIL]"


def test_chainlog_summary_is_redacted():
    summary = map_chainlog_event_to_mesh_summary(
        {"id": "e1", "type": "deploy.completed", "source": "ci", "summary": "emailed a@example.com"},
        redactor=redactor(),
        prefix="Chainlog",
    )

    assert summary == "Chainlog deploy.completed from ci: emailed [EMAIL]"


def test_chainlog_dedupe_prefers_id_and_hash():
    keys = chainlog_dedupe_keys({"id": "e1", "type": "deploy.completed"})

    assert keys[0] == "chainlog:id:e1"
    assert keys[1].startswith("chainlog:hash:")

