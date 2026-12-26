from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any, Mapping, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    data: Any
    text: str = ""
    headers: Mapping[str, str] | None = None


class HttpError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class HttpTransport(Protocol):
    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        json_body: Any | None = None,
        params: Mapping[str, Any] | None = None,
        timeout: float = 10.0,
    ) -> HttpResponse:
        ...


class UrllibTransport:
    """Small JSON HTTP transport with no external runtime dependency."""

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        json_body: Any | None = None,
        params: Mapping[str, Any] | None = None,
        timeout: float = 10.0,
    ) -> HttpResponse:
        final_url = _with_params(url, params)
        request_headers = {"Accept": "application/json"}
        if headers:
            request_headers.update(headers)

        body_bytes = None
        if json_body is not None:
            body_bytes = json.dumps(json_body, separators=(",", ":"), sort_keys=True).encode("utf-8")
            request_headers["Content-Type"] = "application/json"

        request = Request(final_url, data=body_bytes, headers=request_headers, method=method.upper())
        try:
            with urlopen(request, timeout=timeout) as response:
                text = response.read().decode("utf-8")
                return HttpResponse(
                    status_code=response.status,
                    data=_decode_json(text),
                    text=text,
                    headers=dict(response.headers.items()),
                )
        except HTTPError as exc:
            text = exc.read().decode("utf-8", errors="replace")
            raise HttpError(f"HTTP {exc.code} from remote endpoint", status_code=exc.code) from exc
        except URLError as exc:
            raise HttpError(f"Network error from remote endpoint: {exc.reason}") from exc


def _decode_json(text: str) -> Any:
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"text": text}


def _with_params(url: str, params: Mapping[str, Any] | None) -> str:
    if not params:
        return url
    clean = {key: value for key, value in params.items() if value is not None}
    if not clean:
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}{urlencode(clean, doseq=True)}"

