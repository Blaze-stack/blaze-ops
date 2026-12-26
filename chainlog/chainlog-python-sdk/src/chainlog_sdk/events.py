from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def hash_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_artifact(path: str | Path, *, base_path: str | Path | None = None) -> dict[str, Any]:
    file_path = Path(path).resolve()
    base = Path(base_path).resolve() if base_path is not None else Path.cwd().resolve()
    try:
        display_path = file_path.relative_to(base).as_posix()
    except ValueError:
        display_path = file_path.name

    return {
        "path": display_path,
        "sha256": hash_file(file_path),
        "bytes": file_path.stat().st_size,
    }


@dataclass
class ChainlogEvent:
    kind: str
    message: str
    actor: str = "unknown"
    metadata: Mapping[str, Any] = field(default_factory=dict)
    artifacts: list[Mapping[str, Any]] = field(default_factory=list)
    source: str = "chainlog-python-sdk"
    created_at: int = field(default_factory=lambda: int(time.time()))

    def to_payload(self) -> dict[str, Any]:
        kind = self.kind.strip()
        message = self.message.strip()
        actor = self.actor.strip() or "unknown"

        if not kind:
            raise ValueError("event kind is required")
        if not message:
            raise ValueError("event message is required")

        payload: dict[str, Any] = {
            "kind": kind,
            "message": message,
            "actor": actor,
            "metadata": dict(self.metadata),
            "artifacts": [dict(artifact) for artifact in self.artifacts],
            "source": self.source,
            "created_at": self.created_at,
        }
        return payload

    def local_digest(self, previous_hash: str = "") -> str:
        payload = self.to_payload()
        payload["prev_hash"] = previous_hash
        return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()

