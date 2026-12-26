import asyncio
from typing import Any
from typing import Optional

import httpx


class ChainlogClientError(RuntimeError):
    pass


class ChainlogClient:
    def __init__(self, base_url: str, timeout_seconds: float = 5.0, retries: int = 1) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._retries = max(0, retries)

    async def append_event(self, event: dict[str, Any]) -> dict[str, Any]:
        last_error: Optional[Exception] = None

        for attempt in range(self._retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                    response = await client.post(f"{self._base_url}/events", json=event)
                    response.raise_for_status()
                    if response.content:
                        return response.json()
                    return {"status": "accepted"}
            except (httpx.HTTPError, ValueError) as exc:
                last_error = exc
                if attempt < self._retries:
                    await asyncio.sleep(0.1 * (attempt + 1))

        raise ChainlogClientError("Chainlog append failed.") from last_error
