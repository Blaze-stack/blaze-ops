from datetime import datetime, timezone

import responses

from market_sentinel_bot.models import Alert
from market_sentinel_bot.outputs import emit_chainlog, emit_discord


def alert():
    return Alert(
        symbol="ABC",
        rule_type="percent_move",
        severity="warning",
        message="ABC moved 5%",
        action="buy",
        price=100.0,
        timestamp=datetime(2026, 6, 18, tzinfo=timezone.utc),
        details={"actual_percent": 5.0},
    )


@responses.activate
def test_emit_discord_posts_without_printing_credentials():
    url = "https://discord.example/webhook/secret"
    responses.add(responses.POST, url, body="", status=204)

    statuses = emit_discord([alert()], webhook_url=url)

    assert statuses == [204]
    request_body = responses.calls[0].request.body.decode()
    assert "secret" not in request_body
    assert "not financial advice" in request_body


@responses.activate
def test_emit_chainlog_posts_event_payload():
    url = "https://chainlog.example/events"
    responses.add(responses.POST, url, json={}, status=200)

    statuses = emit_chainlog([alert()], chainlog_url=url)

    assert statuses == [200]
    assert b"market_alert" in responses.calls[0].request.body
