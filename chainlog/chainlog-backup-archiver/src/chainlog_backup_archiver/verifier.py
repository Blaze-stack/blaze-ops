"""Bundle verification."""

from __future__ import annotations

import json
import tarfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .bundle import EVENTS_MEMBER, MANIFEST_MEMBER
from .signing import sha256_hex, verify_manifest_signature


@dataclass(frozen=True)
class VerificationResult:
    """Structured verification result for a snapshot bundle."""

    bundle_path: Path
    ok: bool
    event_count: int = 0
    manifest: dict[str, Any] = field(default_factory=dict)
    signature_valid: bool | None = None
    issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "bundle_path": str(self.bundle_path),
            "ok": self.ok,
            "event_count": self.event_count,
            "signature_valid": self.signature_valid,
            "issues": self.issues,
            "warnings": self.warnings,
        }


def _read_bundle_members(bundle_path: Path) -> tuple[dict[str, Any] | None, bytes | None, list[str]]:
    issues: list[str] = []
    try:
        with tarfile.open(bundle_path, mode="r:gz") as archive:
            names = {member.name for member in archive.getmembers() if member.isfile()}
            if MANIFEST_MEMBER not in names:
                issues.append("missing manifest.json")
                return None, None, issues
            if EVENTS_MEMBER not in names:
                issues.append("missing events.jsonl")
                return None, None, issues
            manifest_file = archive.extractfile(MANIFEST_MEMBER)
            events_file = archive.extractfile(EVENTS_MEMBER)
            if manifest_file is None or events_file is None:
                issues.append("could not read required bundle members")
                return None, None, issues
            manifest_bytes = manifest_file.read()
            events_bytes = events_file.read()
    except (OSError, tarfile.TarError) as exc:
        return None, None, [f"could not open bundle: {exc}"]

    try:
        manifest = json.loads(manifest_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, None, [f"invalid manifest.json: {exc}"]
    if not isinstance(manifest, dict):
        return None, None, ["manifest.json is not a JSON object"]
    return manifest, events_bytes, issues


def verify_bundle(
    bundle_path: str | Path,
    *,
    hmac_secret: str | None = None,
    require_signature: bool = False,
) -> VerificationResult:
    """Verify bundle structure, event content hash, count, and optional HMAC."""

    path = Path(bundle_path)
    issues: list[str] = []
    warnings: list[str] = []
    signature_valid: bool | None = None
    manifest, events_bytes, read_issues = _read_bundle_members(path)
    issues.extend(read_issues)
    if manifest is None or events_bytes is None:
        return VerificationResult(path, False, issues=issues, warnings=warnings)

    try:
        event_lines = events_bytes.decode("utf-8").splitlines()
    except UnicodeDecodeError as exc:
        return VerificationResult(
            path,
            False,
            manifest=manifest,
            issues=[*issues, f"events.jsonl is not valid UTF-8: {exc}"],
            warnings=warnings,
        )

    event_count = 0
    for line_number, raw_line in enumerate(event_lines, start=1):
        if not raw_line.strip():
            continue
        try:
            event = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            issues.append(f"invalid events.jsonl line {line_number}: {exc}")
            continue
        if not isinstance(event, dict):
            issues.append(f"events.jsonl line {line_number} is not a JSON object")
            continue
        event_count += 1

    events_meta = manifest.get("events")
    if not isinstance(events_meta, dict):
        issues.append("manifest missing events metadata")
    else:
        expected_hash = events_meta.get("content_sha256")
        if expected_hash != sha256_hex(events_bytes):
            issues.append("events.jsonl SHA-256 does not match manifest")
        expected_count = events_meta.get("count")
        if expected_count != event_count:
            issues.append("events.jsonl count does not match manifest")
        if events_meta.get("content_path") != EVENTS_MEMBER:
            issues.append("manifest events.content_path must be events.jsonl")

    if manifest.get("manifest_version") != "1.0":
        issues.append("unsupported manifest_version")

    signing = manifest.get("signing")
    if signing is None:
        if require_signature:
            issues.append("manifest is not signed")
    elif hmac_secret:
        signature_valid = verify_manifest_signature(manifest, secret=hmac_secret)
        if not signature_valid:
            issues.append("manifest HMAC signature is invalid")
    else:
        warnings.append("manifest is signed but no HMAC secret was provided; signature was not checked")
        if require_signature:
            issues.append("signature verification required but no HMAC secret was provided")

    return VerificationResult(
        bundle_path=path,
        ok=not issues,
        event_count=event_count,
        manifest=manifest,
        signature_valid=signature_valid,
        issues=issues,
        warnings=warnings,
    )
