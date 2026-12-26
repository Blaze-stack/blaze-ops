from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Union

from .config import ServiceConfig


class ClientError(RuntimeError):
    """Raised when an HTTP request fails or a response cannot be decoded."""


@dataclass(frozen=True)
class HttpRequest:
    method: str
    url: str
    headers: dict[str, str]
    body: bytes | None = None


Transport = Callable[[HttpRequest, float], Union[bytes, str]]


def build_url(base_url: str, path: str, query: dict[str, Any] | None = None) -> str:
    url = base_url.rstrip("/") + "/" + path.lstrip("/")
    clean_query = {}
    for key, value in (query or {}).items():
        if value is None:
            continue
        clean_query[key] = value
    if clean_query:
        separator = "&" if "?" in url else "?"
        url = url + separator + urllib.parse.urlencode(clean_query, doseq=True)
    return url


def format_endpoint(path: str, **values: str) -> str:
    quoted = {key: urllib.parse.quote(str(value), safe="") for key, value in values.items()}
    return path.format(**quoted)


def extract_items(response: Any, preferred_keys: tuple[str, ...]) -> list[dict[str, Any]]:
    if isinstance(response, list):
        return [_coerce_item(item) for item in response]
    if isinstance(response, dict):
        for key in preferred_keys + ("items", "data", "results"):
            if key in response:
                value = response[key]
                if isinstance(value, list):
                    return [_coerce_item(item) for item in value]
                if isinstance(value, dict):
                    nested = value.get("items") or value.get("results")
                    if isinstance(nested, list):
                        return [_coerce_item(item) for item in nested]
        return [_coerce_item(response)]
    raise ClientError("Expected JSON object or array response")


def _coerce_item(item: Any) -> dict[str, Any]:
    if isinstance(item, dict):
        return dict(item)
    return {"value": item}


class JsonHttpClient:
    def __init__(self, service: ServiceConfig, transport: Transport | None = None) -> None:
        self.service = service
        self._transport = transport or self._urllib_transport

    def request_json(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        body = None
        headers = {
            "Accept": "application/json",
            "User-Agent": "chainmesh-tui/0.1",
            **self.service.headers,
        }
        if self.service.token_env:
            token = os.environ.get(self.service.token_env)
            if token:
                headers["Authorization"] = f"Bearer {token}"
        if payload is not None:
            body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
            headers["Content-Type"] = "application/json"

        request = HttpRequest(
            method=method.upper(),
            url=build_url(self.service.base_url, path, query),
            headers=headers,
            body=body,
        )
        raw = self._transport(request, self.service.timeout_seconds)
        if raw in (b"", ""):
            return {}
        if isinstance(raw, bytes):
            raw_text = raw.decode("utf-8")
        else:
            raw_text = raw
        try:
            return json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise ClientError(f"Response from {request.url} was not valid JSON") from exc

    @staticmethod
    def _urllib_transport(request: HttpRequest, timeout: float) -> bytes:
        urllib_request = urllib.request.Request(
            request.url,
            data=request.body,
            headers=request.headers,
            method=request.method,
        )
        try:
            with urllib.request.urlopen(urllib_request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            detail = f": {body[:200]}" if body else ""
            raise ClientError(f"HTTP {exc.code} for {request.url}{detail}") from exc
        except urllib.error.URLError as exc:
            raise ClientError(f"Request failed for {request.url}: {exc.reason}") from exc


class ChainlogClient:
    def __init__(self, service: ServiceConfig, transport: Transport | None = None) -> None:
        self.service = service
        self.http = JsonHttpClient(service, transport=transport)

    def events(
        self,
        *,
        limit: int | None = None,
        since: str | None = None,
        extra_query: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        query = dict(extra_query or {})
        if limit is not None:
            query["limit"] = limit
        if since:
            query["since"] = since
        response = self.http.request_json("GET", self.service.endpoint("events"), query=query)
        return extract_items(response, ("events",))


class MeshRelayClient:
    def __init__(self, service: ServiceConfig, transport: Transport | None = None) -> None:
        self.service = service
        self.http = JsonHttpClient(service, transport=transport)

    def rooms(self) -> list[dict[str, Any]]:
        response = self.http.request_json("GET", self.service.endpoint("rooms"))
        return extract_items(response, ("rooms",))

    def messages(
        self,
        room: str,
        *,
        limit: int | None = None,
        since: str | None = None,
        extra_query: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        query = dict(extra_query or {})
        if limit is not None:
            query["limit"] = limit
        if since:
            query["since"] = since
        path = format_endpoint(self.service.endpoint("messages"), room=room)
        response = self.http.request_json("GET", path, query=query)
        return extract_items(response, ("messages",))

    def post_message(
        self,
        room: str,
        text: str,
        *,
        author: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"text": text}
        if author:
            payload["author"] = author
        if metadata:
            payload["metadata"] = metadata
        path = format_endpoint(self.service.endpoint("post_message"), room=room)
        response = self.http.request_json("POST", path, payload=payload)
        if isinstance(response, dict):
            return response
        return {"response": response}
