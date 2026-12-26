from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib import error, request


def events_url(base_url: str) -> str:
    return f"{base_url.rstrip('/')}/events"


def post_event(chainlog_url: str, event: dict[str, Any], timeout: float = 10) -> dict[str, Any]:
    body = json.dumps(event, separators=(",", ":"), sort_keys=True).encode("utf-8")
    req = request.Request(
        events_url(chainlog_url),
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "User-Agent": "machine-fleet-agent/0.1.0",
        },
    )
    try:
        with request.urlopen(req, timeout=timeout) as response:
            response_body = response.read(4096).decode("utf-8", errors="replace")
            return {"ok": True, "status": response.status, "body": response_body}
    except error.HTTPError as exc:
        response_body = exc.read(4096).decode("utf-8", errors="replace")
        return {"ok": False, "status": exc.code, "body": response_body}
    except error.URLError as exc:
        return {"ok": False, "status": None, "body": str(exc.reason)}


def write_json(path: Path, event: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(event, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp_path.replace(path)
