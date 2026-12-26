"""Small HTTP client for public Chainlog event feeds."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping

from .errors import ArchiverError
from .loader import extract_events


DEFAULT_USER_AGENT = "chainlog-backup-archiver/0.1"


@dataclass(frozen=True)
class ChainlogClient:
    """HTTP client for public Chainlog JSON feeds."""

    timeout_seconds: float = 30.0
    user_agent: str = DEFAULT_USER_AGENT

    def fetch_events(self, url: str) -> list[dict[str, Any]]:
        """Fetch events from a Chainlog-compatible JSON endpoint."""

        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": self.user_agent,
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                status = getattr(response, "status", 200)
                body = response.read()
        except urllib.error.HTTPError as exc:
            raise ArchiverError(f"Chainlog feed returned HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise ArchiverError(f"could not reach Chainlog feed: {exc.reason}") from exc

        if status < 200 or status >= 300:
            raise ArchiverError(f"Chainlog feed returned HTTP {status}")

        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ArchiverError("Chainlog feed did not return valid JSON") from exc
        return extract_events(payload)

    def publish_event(self, url: str, event: Mapping[str, Any]) -> int:
        """POST one event to a Chainlog-compatible endpoint and return HTTP status."""

        body = json.dumps(event, sort_keys=True, separators=(",", ":")).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": self.user_agent,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                status = getattr(response, "status", 200)
                response.read()
        except urllib.error.HTTPError as exc:
            raise ArchiverError(f"Chainlog publish endpoint returned HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise ArchiverError(f"could not reach Chainlog publish endpoint: {exc.reason}") from exc
        if status < 200 or status >= 300:
            raise ArchiverError(f"Chainlog publish endpoint returned HTTP {status}")
        return int(status)
