import respx
import pytest
from httpx import Response

from ops_briefing_ai.config import Settings
from ops_briefing_ai.llm import maybe_generate_llm_summary
from ops_briefing_ai.models import EventCategory, NormalizedEvent, SourceType


@pytest.mark.asyncio
@respx.mock
async def test_llm_http_call_is_optional_and_provider_neutral():
    route = respx.post("https://llm.example.test/brief").mock(
        return_value=Response(200, json={"summary": "LLM says investigate the outage."})
    )
    settings = Settings(LLM_API_URL="https://llm.example.test/brief", LLM_API_KEY="test-key")
    events = [
        NormalizedEvent(
            source=SourceType.local,
            category=EventCategory.incident,
            title="API outage",
        )
    ]

    summary = await maybe_generate_llm_summary(events, settings, enabled=True)

    assert summary == "LLM says investigate the outage."
    assert route.called
    assert route.calls.last.request.headers["authorization"] == "Bearer test-key"
    assert "API outage" in route.calls.last.request.content.decode()


@pytest.mark.asyncio
async def test_llm_skips_without_config():
    settings = Settings()

    summary = await maybe_generate_llm_summary([], settings, enabled=True)

    assert summary is None
