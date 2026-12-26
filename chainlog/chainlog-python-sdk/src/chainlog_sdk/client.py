from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Mapping

from .events import ChainlogEvent


class ChainlogClientError(RuntimeError):
    """Raised when a Chainlog HTTP request fails."""


def normalize_base_url(base_url: str) -> str:
    clean = base_url.strip().rstrip("/")
    if not clean:
        raise ValueError("base_url is required")
    return clean


def normalize_event_list(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]

    if isinstance(payload, dict):
        for key in ("events", "items", "results", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
        if all(key in payload for key in ("kind", "message")):
            return [payload]

    return []


class ChainlogClient:
    def __init__(
        self,
        base_url: str,
        *,
        token: str | None = None,
        timeout: float = 10.0,
        user_agent: str = "chainlog-python-sdk/0.1",
    ) -> None:
        self.base_url = normalize_base_url(base_url)
        self.token = token
        self.timeout = timeout
        self.user_agent = user_agent

    def append(self, event: ChainlogEvent | Mapping[str, Any]) -> dict[str, Any]:
        payload = event.to_payload() if isinstance(event, ChainlogEvent) else dict(event)
        return self._request("POST", "/events", payload=payload)

    def events(self, *, limit: int | None = None, kind: str | None = None) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if limit is not None:
            query["limit"] = limit
        if kind:
            query["kind"] = kind
        return normalize_event_list(self._request("GET", "/events", query=query))

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def verify(self) -> dict[str, Any]:
        return self._request("GET", "/verify")

    def _request(
        self,
        method: str,
        path: str,
        *,
        payload: Mapping[str, Any] | None = None,
        query: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = self._url(path, query=query)
        body = None
        headers = {
            "Accept": "application/json",
            "User-Agent": self.user_agent,
        }

        if payload is not None:
            body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
            headers["Content-Type"] = "application/json"

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        request = urllib.request.Request(url, data=body, headers=headers, method=method.upper())

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8", errors="replace")
                if not raw.strip():
                    return {"status": getattr(response, "status", None)}
                decoded = json.loads(raw)
                if isinstance(decoded, dict):
                    return decoded
                return {"data": decoded}
        except urllib.error.HTTPError as exc:
            detail = exc.read(2048).decode("utf-8", errors="replace")
            raise ChainlogClientError(f"Chainlog HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise ChainlogClientError(f"Chainlog request failed: {exc.reason}") from exc
        except json.JSONDecodeError as exc:
            raise ChainlogClientError(f"Chainlog returned invalid JSON: {exc.msg}") from exc

    def _url(self, path: str, *, query: Mapping[str, Any] | None = None) -> str:
        clean_path = "/" + path.strip("/")
        url = self.base_url + clean_path
        filtered = {
            key: value
            for key, value in (query or {}).items()
            if value is not None and value != ""
        }
        if filtered:
            url += "?" + urllib.parse.urlencode(filtered)
        return url

