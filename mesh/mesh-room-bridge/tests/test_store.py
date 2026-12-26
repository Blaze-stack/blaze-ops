from mesh_room_bridge.store import DedupeStore


def test_store_dedupes_any_alias(tmp_path):
    store = DedupeStore(tmp_path / "history.sqlite3")

    assert store.has_seen(["a", "b"]) is False
    store.mark_seen(["a", "b"])

    assert store.has_seen(["b"]) is True
    assert store.has_seen(["c", "a"]) is True


def test_store_records_and_exports_events(tmp_path):
    store = DedupeStore(tmp_path / "history.sqlite3")
    event = {"id": "e1", "type": "mesh.message", "summary": "safe"}

    store.record_event(event, direction="mesh_to_chainlog", room_id="ops", dedupe_keys=["k1"])
    exported = store.export_jsonl(tmp_path / "export.jsonl")

    assert '"id": "e1"' in exported
    assert (tmp_path / "export.jsonl").read_text(encoding="utf-8") == exported


def test_store_cursors(tmp_path):
    store = DedupeStore(tmp_path / "history.sqlite3")

    assert store.get_cursor("chainlog") is None
    store.set_cursor("chainlog", "2026-01-01T00:00:00Z")

    assert store.get_cursor("chainlog") == "2026-01-01T00:00:00Z"

