import httpx

from ops_briefing_ai.config import Settings
from ops_briefing_ai.models import Briefing
from ops_briefing_ai.rendering import render_markdown


async def maybe_post_chainlog(briefing: Briefing, settings: Settings, enabled: bool) -> bool:
    if not enabled or not settings.chainlog_post_url:
        return False
    headers = {"Content-Type": "application/json"}
    if settings.chainlog_api_key:
        headers["Authorization"] = f"Bearer {settings.chainlog_api_key}"
    payload = {
        "type": "ops.briefing",
        "title": briefing.title,
        "summary": briefing.summary,
        "briefing": briefing.model_dump(mode="json"),
    }
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
        response = await client.post(str(settings.chainlog_post_url), json=payload, headers=headers)
        response.raise_for_status()
    return True


async def maybe_send_discord(briefing: Briefing, settings: Settings, enabled: bool) -> bool:
    if not enabled or not settings.discord_webhook_url:
        return False
    content = render_markdown(briefing)
    if len(content) > 1900:
        content = content[:1890].rstrip() + "\n..."
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
        response = await client.post(str(settings.discord_webhook_url), json={"content": content})
        response.raise_for_status()
    return True

