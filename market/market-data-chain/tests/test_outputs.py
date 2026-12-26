from __future__ import annotations

import json

from market_data_chain.models import MarketRecord
from market_data_chain.outputs import build_alert_event, build_snapshot_event, discord_payload, publish_event


def test_snapshot_and_discord_payload_are_public_safe():
    record = MarketRecord(
        source="unit",
        symbol="DEMO",
        timestamp="2026-06-18T12:00:00Z",
        close=104.0,
        price=104.0,
        raw={"api_key": "secret-redacted"},
    )

    event = build_snapshot_event(record, {"sma_3": 103.0})
    payload = discord_payload(event)
    rendered = json.dumps({"event": event, "discord": payload})

    assert event["type"] == "market.snapshot"
    assert event["market"]["close"] == 104.0
    assert "raw" not in event
    assert "secret-redacted" not in rendered
    assert payload["content"] == "`market.snapshot` DEMO"


def test_alert_event_contains_alert_metadata_without_credentials():
    record = MarketRecord(source="unit", symbol="DEMO", timestamp="2026-06-18T12:00:00Z", close=104.0, price=104.0)
    event = build_alert_event(record, {"name": "rule", "message": "hit", "value": 104.0}, {})

    assert event["type"] == "market.alert"
    assert event["alert"]["name"] == "rule"
    assert "secret-redacted" not in json.dumps(event).lower()


def test_publish_event_skips_disabled_output():
    event = {"type": "market.snapshot", "symbol": "DEMO", "market": {"close": 1.0}}

    results = publish_event([{"type": "chainlog", "enabled": False, "url": "https://example.com/events"}], event)

    assert len(results) == 1
    assert results[0].output_type == "chainlog"
    assert results[0].status == "skipped"
