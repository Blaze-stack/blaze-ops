from chainlog_search_api.models import normalize_event
from chainlog_search_api.storage import EventStore


def seed(store: EventStore) -> None:
    events = [
        normalize_event(
            {
                "sequence": 1,
                "hash": "h1",
                "timestamp": "2026-06-18T01:00:00Z",
                "kind": "deploy",
                "message": "Search API deployed",
                "actor": "edie",
                "metadata": {"service": "chainlog"},
            }
        ),
        normalize_event(
            {
                "sequence": 2,
                "hash": "h2",
                "timestamp": "2026-06-18T02:00:00Z",
                "kind": "audit",
                "message": "Mirror sync completed",
                "actor": "system",
            }
        ),
    ]
    store.upsert_events(events)


def test_search_uses_fts_when_available(store: EventStore):
    seed(store)

    results = store.search("deployed")

    assert store.fts_enabled is True
    assert [event.hash for event in results] == ["h1"]


def test_search_falls_back_to_like_when_fts_unavailable(monkeypatch, tmp_path):
    store = EventStore(tmp_path / "fallback.sqlite3")
    seed(store)
    monkeypatch.setattr(store, "_detect_fts", lambda conn: False)

    results = store.search("mirror")

    assert store.fts_enabled is False
    assert [event.hash for event in results] == ["h2"]


def test_timeline_groups_by_day_and_kind(store: EventStore):
    seed(store)

    timeline = store.timeline()

    assert {"day": "2026-06-18", "kind": "audit", "count": 1} in timeline
    assert {"day": "2026-06-18", "kind": "deploy", "count": 1} in timeline
