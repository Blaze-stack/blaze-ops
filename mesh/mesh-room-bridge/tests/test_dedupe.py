from mesh_room_bridge.clients import verify_mesh_message
from mesh_room_bridge.config import MeshRoomConfig, RedactionConfig
from mesh_room_bridge.mapping import map_mesh_message_to_chainlog_event
from mesh_room_bridge.redaction import Redactor
from mesh_room_bridge.store import DedupeStore


def test_dedupe_by_hash_when_message_id_missing(tmp_path):
    store = DedupeStore(tmp_path / "history.sqlite3")
    redactor = Redactor(RedactionConfig(patterns=()))
    room = MeshRoomConfig(id="ops")

    first = map_mesh_message_to_chainlog_event(
        room=room,
        message={"text": "same"},
        integrity=verify_mesh_message({"text": "same"}),
        redactor=redactor,
        source="bridge",
    )
    second = map_mesh_message_to_chainlog_event(
        room=room,
        message={"body": "same"},
        integrity=verify_mesh_message({"body": "same"}),
        redactor=redactor,
        source="bridge",
    )

    store.mark_seen(first.dedupe_keys)

    assert store.has_seen(second.dedupe_keys)

