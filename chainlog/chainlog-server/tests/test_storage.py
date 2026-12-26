import sqlite3

from chainlog_server.storage import SQLiteChainlogStore, compute_event_hash


def test_hash_is_stable_for_canonical_event_content():
    first_hash = compute_event_hash(
        sequence=1,
        timestamp="2026-06-18T12:00:00.000Z",
        kind="notice",
        message="Hello",
        actor=None,
        metadata={"b": 2, "a": 1},
        previous_hash=None,
    )
    second_hash = compute_event_hash(
        sequence=1,
        timestamp="2026-06-18T12:00:00.000Z",
        kind="notice",
        message="Hello",
        actor=None,
        metadata={"a": 1, "b": 2},
        previous_hash=None,
    )

    assert first_hash == second_hash
    assert len(first_hash) == 64


def test_verify_reports_first_tampered_sequence(tmp_path):
    db_path = tmp_path / "chainlog.sqlite3"
    store = SQLiteChainlogStore(db_path)
    store.append_event(kind="notice", message="First")
    second = store.append_event(kind="notice", message="Second")

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE events SET message = ? WHERE sequence = ?",
            ("Edited after append", second.sequence),
        )

    result = store.verify_chain()

    assert result.ok is False
    assert result.event_count == 2
    assert result.broken_sequence == 2
    assert result.reason == "stored hash does not match canonical event content"


def test_verify_reports_sequence_gap(tmp_path):
    db_path = tmp_path / "chainlog.sqlite3"
    store = SQLiteChainlogStore(db_path)
    store.append_event(kind="notice", message="First")
    store.append_event(kind="notice", message="Second")

    with sqlite3.connect(db_path) as conn:
        conn.execute("DELETE FROM events WHERE sequence = 1")

    result = store.verify_chain()

    assert result.ok is False
    assert result.broken_sequence == 1
    assert result.reason == "expected sequence 1, found 2"


def test_verify_reports_corrupt_metadata(tmp_path):
    db_path = tmp_path / "chainlog.sqlite3"
    store = SQLiteChainlogStore(db_path)
    store.append_event(kind="notice", message="First")

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE events SET metadata = ? WHERE sequence = ?",
            ("not-json", 1),
        )

    result = store.verify_chain()

    assert result.ok is False
    assert result.broken_sequence == 1
    assert result.reason == "event 1 has invalid metadata JSON"
