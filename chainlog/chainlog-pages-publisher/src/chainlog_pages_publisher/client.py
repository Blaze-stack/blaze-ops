from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class ChainlogFetchError(RuntimeError):
    """Raised when Chainlog event fetching fails."""


def fetch_events(chainlog_url: str, *, limit: int = 100, timeout: float = 10.0) -> list[dict[str, Any]]:
    base_url = chainlog_url.rstrip("/")
    if not base_url:
        raise ValueError("chainlog_url is required")
    query = urlencode({"limit": str(limit)})
    request = Request(
        f"{base_url}/events?{query}",
        headers={"Accept": "application/json", "User-Agent": "chainlog-pages-publisher/0.1.0"},
        method="GET",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise ChainlogFetchError(f"Chainlog returned HTTP {exc.code}: {body}") from exc
    except URLError as exc:
        raise ChainlogFetchError(f"Chainlog request failed: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise ChainlogFetchError("Chainlog returned invalid JSON") from exc

    events = normalize_events(payload)
    return events[:limit]


def normalize_events(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [event for event in payload if isinstance(event, dict)]
    if isinstance(payload, dict):
        for key in ("events", "items", "data", "results"):
            value = payload.get(key)
            if isinstance(value, list):
                return [event for event in value if isinstance(event, dict)]
    return []
