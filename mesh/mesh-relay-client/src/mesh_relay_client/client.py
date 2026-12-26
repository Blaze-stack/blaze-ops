from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional


class MeshRelayError(RuntimeError):
    """Raised when the relay returns an error or cannot be reached."""


@dataclass(frozen=True)
class PostPayload:
    sender: str
    content: str

    def to_json(self) -> dict[str, str]:
        sender = self.sender.strip()
        content = self.content.strip()
        if not sender:
            raise ValueError("sender is required")
        if not content:
            raise ValueError("content is required")
        return {"sender": sender, "content": content}


class MeshRelayClient:
    def __init__(self, base_url: str, post_secret: Optional[str] = None, timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.post_secret = post_secret
        self.timeout = timeout

    def post_message(self, room: str, sender: str, content: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/rooms/{quote_room(room)}/messages",
            json_body=PostPayload(sender=sender, content=content).to_json(),
            include_secret=True,
        )

    def list_messages(
        self,
        room: str,
        *,
        after: Optional[int] = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        query: dict[str, Any] = {"limit": limit}
        if after is not None:
            query["after"] = after
        return self._request("GET", f"/rooms/{quote_room(room)}/messages", query=query)

    def verify_room(self, room: str) -> dict[str, Any]:
        return self._request("GET", f"/rooms/{quote_room(room)}/verify")

    def websocket_url(self, room: str) -> str:
        parsed = urllib.parse.urlsplit(self.base_url)
        scheme = "wss" if parsed.scheme == "https" else "ws"
        netloc = parsed.netloc
        path = parsed.path.rstrip("/")
        return urllib.parse.urlunsplit((scheme, netloc, f"{path}/rooms/{quote_room(room)}/ws", "", ""))

    def _request(
        self,
        method: str,
        path: str,
        *,
        query: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
        include_secret: bool = False,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"
        body = None
        headers = {"Accept": "application/json"}
        if json_body is not None:
            body = json.dumps(json_body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if include_secret and self.post_secret:
            headers["X-Mesh-Relay-Secret"] = self.post_secret

        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = response.read()
                if not data:
                    return {}
                return json.loads(data.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise MeshRelayError(f"relay returned HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise MeshRelayError(f"could not reach relay: {exc.reason}") from exc
        except json.JSONDecodeError as exc:
            raise MeshRelayError("relay returned invalid JSON") from exc


def quote_room(room: str) -> str:
    normalized = room.strip()
    if not normalized:
        raise ValueError("room is required")
    return urllib.parse.quote(normalized, safe="")
