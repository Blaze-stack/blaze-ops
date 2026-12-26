from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlparse

from .config import SourceConfig
from .models import utc_now


class SourceError(RuntimeError):
    """Raised when a capacity source cannot be fetched or parsed."""


@dataclass
class SourceResult:
    source: str
    payload: Any
    fetched_at: datetime


class CapacitySource(Protocol):
    def fetch(self) -> SourceResult:
        ...


class LocalJsonSource:
    def __init__(self, config: SourceConfig) -> None:
        if not config.path:
            raise SourceError(f"local source '{config.name}' missing path")
        self.config = config

    def fetch(self) -> SourceResult:
        path = Path(self.config.path or "")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise SourceError(f"local source '{self.config.name}' file not found: {path}") from exc
        except json.JSONDecodeError as exc:
            raise SourceError(f"local source '{self.config.name}' invalid JSON at line {exc.lineno}") from exc
        return SourceResult(source=self.config.name, payload=payload, fetched_at=utc_now())


class HttpJsonSource:
    def __init__(self, config: SourceConfig) -> None:
        if not config.url:
            raise SourceError(f"http source '{config.name}' missing url")
        self.config = config

    def fetch(self) -> SourceResult:
        request = urllib.request.Request(
            self.config.url,
            headers=dict(self.config.headers),
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                status = getattr(response, "status", 200)
                if status < 200 or status >= 300:
                    raise SourceError(f"http source '{self.config.name}' returned status {status}")
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise SourceError(f"http source '{self.config.name}' returned status {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise SourceError(f"http source '{self.config.name}' failed to fetch {_safe_url(self.config.url)}") from exc
        except json.JSONDecodeError as exc:
            raise SourceError(f"http source '{self.config.name}' returned invalid JSON at line {exc.lineno}") from exc
        return SourceResult(source=self.config.name, payload=payload, fetched_at=utc_now())


def build_source(config: SourceConfig) -> CapacitySource:
    if config.type == "local_json":
        return LocalJsonSource(config)
    if config.type == "http":
        return HttpJsonSource(config)
    raise SourceError(f"unsupported source type: {config.type}")


def fetch_all(source_configs: list[SourceConfig]) -> list[SourceResult]:
    return [build_source(config).fetch() for config in source_configs]


def _safe_url(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
