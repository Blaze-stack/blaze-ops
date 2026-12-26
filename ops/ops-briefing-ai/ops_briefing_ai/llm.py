from typing import Any, Optional

import httpx

from ops_briefing_ai.config import Settings
from ops_briefing_ai.models import NormalizedEvent


async def maybe_generate_llm_summary(
    events: list[NormalizedEvent], settings: Settings, enabled: bool
) -> Optional[str]:
    if not enabled or not settings.llm_api_url or not settings.llm_api_key:
        return None
    prompt = build_prompt(events)
    payload: dict[str, Any] = {"prompt": prompt}
    if settings.llm_model:
        payload["model"] = settings.llm_model
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
        response = await client.post(str(settings.llm_api_url), json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
    return extract_summary(data)


def build_prompt(events: list[NormalizedEvent]) -> str:
    compact = [
        {
            "source": event.source.value,
            "category": event.category.value,
            "severity": event.severity.value,
            "title": event.title,
            "service": event.service,
            "status": event.status,
            "details": event.details,
        }
        for event in events[:50]
    ]
    return (
        "Write a concise operations briefing summary in 2 sentences or fewer. "
        "Do not invent facts. Events: "
        f"{compact}"
    )


def extract_summary(data: dict[str, Any]) -> str:
    for key in ("summary", "text", "output", "content"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        first = choices[0]
        if isinstance(first, dict):
            message = first.get("message")
            if isinstance(message, dict) and isinstance(message.get("content"), str):
                return message["content"].strip()
            if isinstance(first.get("text"), str):
                return first["text"].strip()
    return "LLM endpoint returned no summary text."
