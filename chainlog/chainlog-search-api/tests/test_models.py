from datetime import timezone

import pytest

from chainlog_search_api.models import normalize_event


def test_normalize_event_accepts_aliases_and_preserves_extra_metadata():
    event = normalize_event(
        {
            "seq": "7",
            "id": "abc123",
            "created_at": "2026-06-18T01:00:00Z",
            "type": "deploy",
            "body": "Released search API",
            "user": "edie",
            "environment": "prod",
        }
    )

    assert event.sequence == 7
    assert event.hash == "abc123"
    assert event.timestamp.tzinfo == timezone.utc
    assert event.kind == "deploy"
    assert event.message == "Released search API"
    assert event.actor == "edie"
    assert event.metadata == {"environment": "prod"}


def test_normalize_event_rejects_missing_hash():
    with pytest.raises(ValueError, match="missing hash"):
        normalize_event({"sequence": 1, "message": "no identifier"})
