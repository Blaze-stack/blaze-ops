import respx
import pytest
from httpx import Response

from ops_briefing_ai.config import Settings
from ops_briefing_ai.models import Briefing
from ops_briefing_ai.outputs import maybe_post_chainlog, maybe_send_discord


@pytest.mark.asyncio
@respx.mock
async def test_post_chainlog_ops_briefing_event():
    route = respx.post("https://chainlog.example.test/events").mock(return_value=Response(201))
    settings = Settings(
        CHAINLOG_POST_URL="https://chainlog.example.test/events",
        CHAINLOG_API_KEY="chainlog-key",
    )
    briefing = Briefing(title="Ops", summary="All clear.")

    posted = await maybe_post_chainlog(briefing, settings, enabled=True)

    assert posted is True
    assert route.called
    body = route.calls.last.request.content.decode()
    assert "ops.briefing" in body
    assert route.calls.last.request.headers["authorization"] == "Bearer chainlog-key"


@pytest.mark.asyncio
@respx.mock
async def test_send_discord_webhook():
    route = respx.post("https://discord.example.test/webhook").mock(return_value=Response(204))
    settings = Settings(DISCORD_WEBHOOK_URL="https://discord.example.test/webhook")
    briefing = Briefing(title="Ops", summary="All clear.")

    sent = await maybe_send_discord(briefing, settings, enabled=True)

    assert sent is True
    assert route.called
    assert "All clear" in route.calls.last.request.content.decode()
