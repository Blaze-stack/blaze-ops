"""Optional backup completion outputs."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Mapping

from .client import ChainlogClient
from .manifest import utc_now_iso


def build_backup_completed_event(
    *,
    manifest: Mapping[str, Any],
    bundle_path: str | Path,
    bundle_sha256: str,
) -> dict[str, Any]:
    """Build a Chainlog-style backup.completed event."""

    events_meta = manifest.get("events") if isinstance(manifest.get("events"), Mapping) else {}
    source_meta = manifest.get("source") if isinstance(manifest.get("source"), Mapping) else {}
    return {
        "id": f"backup-{uuid.uuid4().hex}",
        "type": "backup.completed",
        "created_at": utc_now_iso(),
        "data": {
            "bundle_name": Path(bundle_path).name,
            "bundle_path": str(Path(bundle_path)),
            "bundle_sha256": bundle_sha256,
            "event_count": events_meta.get("count"),
            "events_sha256": events_meta.get("content_sha256"),
            "source": source_meta,
            "signed": "signing" in manifest,
        },
    }


def write_event_jsonl(path: str | Path, event: Mapping[str, Any]) -> None:
    """Append an event to a local JSONL output file."""

    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, sort_keys=True, separators=(",", ":")) + "\n")


def publish_backup_completed(
    *,
    publish_url: str | None,
    jsonl_path: str | Path | None,
    event: Mapping[str, Any],
    client: ChainlogClient | None = None,
) -> dict[str, Any]:
    """Publish backup.completed to configured outputs."""

    result: dict[str, Any] = {}
    if jsonl_path:
        write_event_jsonl(jsonl_path, event)
        result["jsonl_path"] = str(jsonl_path)
    if publish_url:
        status = (client or ChainlogClient()).publish_event(publish_url, event)
        result["publish_status"] = status
    return result
