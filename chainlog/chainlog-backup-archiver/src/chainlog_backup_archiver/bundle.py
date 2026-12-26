"""Snapshot bundle writing and manifest reading."""

from __future__ import annotations

import io
import json
import tarfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .errors import ArchiverError
from .manifest import build_manifest, utc_now_iso
from .signing import canonical_json_bytes, sha256_hex, sign_manifest


EVENTS_MEMBER = "events.jsonl"
MANIFEST_MEMBER = "manifest.json"
BUNDLE_PREFIX = "chainlog-snapshot-"
BUNDLE_SUFFIX = ".tar.gz"


@dataclass(frozen=True)
class BundleWriteResult:
    """Result metadata returned after writing a snapshot bundle."""

    bundle_path: Path
    manifest: dict[str, Any]
    bundle_sha256: str


def events_to_jsonl_bytes(events: list[Mapping[str, Any]]) -> bytes:
    """Serialize events as stable newline-delimited JSON."""

    lines = [
        json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        for event in events
    ]
    return ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")


def _safe_archive_dir(archive_dir: str | Path) -> Path:
    path = Path(archive_dir).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    if not path.is_dir():
        raise ArchiverError(f"archive path is not a directory: {path}")
    return path.resolve()


def _timestamp_for_name(created_at: str) -> str:
    return created_at.replace("-", "").replace(":", "").replace("+00:00", "Z")


def _candidate_bundle_path(archive_dir: Path, created_at: str, events_sha256: str) -> Path:
    timestamp = _timestamp_for_name(created_at).replace("Z", "") + "Z"
    base_name = f"{BUNDLE_PREFIX}{timestamp}-{events_sha256[:12]}{BUNDLE_SUFFIX}"
    candidate = archive_dir / base_name
    if not candidate.exists():
        return candidate
    return archive_dir / f"{BUNDLE_PREFIX}{timestamp}-{events_sha256[:12]}-{uuid.uuid4().hex[:6]}{BUNDLE_SUFFIX}"


def _tar_bytes(files: Mapping[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz", format=tarfile.PAX_FORMAT) as archive:
        for name, content in files.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(content)
            info.mtime = 0
            archive.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


def write_snapshot_bundle(
    *,
    events: list[Mapping[str, Any]],
    archive_dir: str | Path,
    source: Mapping[str, Any],
    hmac_secret: str | None = None,
    signing_key_id: str | None = None,
    created_at: str | None = None,
) -> BundleWriteResult:
    """Write one timestamped compressed snapshot bundle."""

    archive_root = _safe_archive_dir(archive_dir)
    created = created_at or utc_now_iso()
    events_bytes = events_to_jsonl_bytes(events)
    events_hash = sha256_hex(events_bytes)
    placeholder_name = _candidate_bundle_path(archive_root, created, events_hash).name
    manifest = build_manifest(
        bundle_name=placeholder_name,
        source=source,
        events=list(events),
        events_sha256=events_hash,
        created_at=created,
    )
    if hmac_secret:
        manifest = sign_manifest(manifest, secret=hmac_secret, key_id=signing_key_id)

    manifest_bytes = canonical_json_bytes(manifest) + b"\n"
    bundle_bytes = _tar_bytes(
        {
            EVENTS_MEMBER: events_bytes,
            MANIFEST_MEMBER: manifest_bytes,
        }
    )
    bundle_path = archive_root / placeholder_name
    temp_path = archive_root / f".{placeholder_name}.{uuid.uuid4().hex}.tmp"
    temp_path.write_bytes(bundle_bytes)
    temp_path.replace(bundle_path)
    return BundleWriteResult(
        bundle_path=bundle_path,
        manifest=manifest,
        bundle_sha256=sha256_hex(bundle_path.read_bytes()),
    )


def read_bundle_manifest(bundle_path: str | Path) -> dict[str, Any]:
    """Read manifest.json from a tar.gz snapshot bundle without extracting it."""

    try:
        with tarfile.open(Path(bundle_path), mode="r:gz") as archive:
            member = archive.getmember(MANIFEST_MEMBER)
            extracted = archive.extractfile(member)
            if extracted is None:
                raise ArchiverError("manifest.json could not be read from bundle")
            payload = extracted.read()
    except KeyError as exc:
        raise ArchiverError("bundle does not contain manifest.json") from exc
    except tarfile.TarError as exc:
        raise ArchiverError(f"invalid tar.gz bundle: {bundle_path}") from exc

    try:
        manifest = json.loads(payload.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise ArchiverError("manifest.json is not valid JSON") from exc
    if not isinstance(manifest, dict):
        raise ArchiverError("manifest.json is not a JSON object")
    return manifest
