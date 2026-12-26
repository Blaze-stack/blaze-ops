import sqlite3

from app.storage import GENESIS_HASH, MessageStore, content_hash


def test_append_messages_builds_per_room_hash_chain(tmp_path):
    store = MessageStore(tmp_path / "relay.db")

    first = store.append_message("General", "alice", "hello")
    second = store.append_message("general", "bob", "hi")
    other = store.append_message("random", "carol", "separate")

    assert first.room == "general"
    assert first.sequence == 1
    assert first.previous_hash == GENESIS_HASH
    assert first.content_hash == content_hash("hello")
    assert second.sequence == 2
    assert second.previous_hash == first.message_hash
    assert other.sequence == 1
    assert other.previous_hash == GENESIS_HASH


def test_verify_room_detects_tampered_content(tmp_path):
    db_path = tmp_path / "relay.db"
    store = MessageStore(db_path)
    store.append_message("general", "alice", "original")

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE messages SET content = ? WHERE room = ? AND sequence = ?",
            ("changed", "general", 1),
        )

    result = store.verify_room("general")

    assert result["valid"] is False
    assert result["checked"] == 1
    assert result["errors"][0]["field"] == "content_hash"


def test_list_messages_supports_after_and_limit(tmp_path):
    store = MessageStore(tmp_path / "relay.db")
    for i in range(5):
        store.append_message("general", "alice", f"message {i}")

    messages = store.list_messages("general", after=2, limit=2)

    assert [message.sequence for message in messages] == [3, 4]
