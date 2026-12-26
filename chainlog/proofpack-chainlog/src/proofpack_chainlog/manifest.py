from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


MANIFEST_VERSION = 1
SIGNATURE_ALGORITHM = "HMAC-SHA256"


class ManifestError(RuntimeError):
    """Raised when a manifest cannot be created, verified, or published."""


@dataclass(frozen=True)
class VerificationResult:
    ok: bool
    signature_ok: bool
    root_hash_ok: bool
    checked_files: int
    missing_files: list[str]
    changed_files: list[str]
    unexpected_errors: list[str]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def discover_files(paths: Iterable[Path], base_dir: Path) -> list[dict[str, Any]]:
    base_dir = base_dir.resolve()
    files: list[dict[str, Any]] = []
    for input_path in paths:
        path = input_path.resolve()
        if not path.exists():
            raise ManifestError(f"Input path does not exist: {input_path}")
        if path.is_dir():
            candidates = sorted(p for p in path.rglob("*") if p.is_file())
        elif path.is_file():
            candidates = [path]
        else:
            raise ManifestError(f"Input path is not a regular file or directory: {input_path}")

        for file_path in candidates:
            try:
                relative_path = file_path.relative_to(base_dir)
            except ValueError as exc:
                raise ManifestError(f"Input path is outside base directory: {file_path}") from exc

            files.append(
                {
                    "path": relative_path.as_posix(),
                    "size": file_path.stat().st_size,
                    "sha256": sha256_file(file_path),
                }
            )

    deduped = {record["path"]: record for record in files}
    return [deduped[key] for key in sorted(deduped)]


def aggregate_root_hash(file_records: Iterable[dict[str, Any]]) -> str:
    leaves = []
    for record in sorted(file_records, key=lambda item: item["path"]):
        payload = f"{record['path']}\0{record['size']}\0{record['sha256']}".encode("utf-8")
        leaves.append(hashlib.sha256(payload).digest())

    if not leaves:
        return hashlib.sha256(b"proofpack-empty-root").hexdigest()

    level = leaves
    while len(level) > 1:
        next_level = []
        for index in range(0, len(level), 2):
            left = level[index]
            right = level[index + 1] if index + 1 < len(level) else left
            next_level.append(hashlib.sha256(left + right).digest())
        level = next_level
    return level[0].hex()


def canonical_json(data: dict[str, Any]) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def unsigned_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    clone = json.loads(json.dumps(manifest))
    clone.get("signer", {}).pop("signature", None)
    return clone


def sign_manifest(manifest: dict[str, Any], secret: str) -> str:
    if not secret:
        raise ManifestError("HMAC secret is required")
    digest = hmac.new(secret.encode("utf-8"), canonical_json(unsigned_manifest(manifest)), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii")


def create_manifest(paths: Iterable[Path], base_dir: Path, signer_id: str, secret: str) -> dict[str, Any]:
    file_records = discover_files(paths, base_dir)
    if not file_records:
        raise ManifestError("No files found to include in manifest")

    manifest: dict[str, Any] = {
        "version": MANIFEST_VERSION,
        "created_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "root_hash": aggregate_root_hash(file_records),
        "files": file_records,
        "signer": {
            "id": signer_id,
            "algorithm": SIGNATURE_ALGORITHM,
        },
    }
    manifest["signer"]["signature"] = sign_manifest(manifest, secret)
    return manifest


def load_manifest(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            manifest = json.load(handle)
    except OSError as exc:
        raise ManifestError(f"Could not read manifest: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ManifestError(f"Manifest is not valid JSON: {path}") from exc

    if not isinstance(manifest, dict):
        raise ManifestError("Manifest JSON must be an object")
    return manifest


def write_manifest(manifest: dict[str, Any], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")


def verify_manifest(manifest_path: Path, base_dir: Path, secret: str) -> VerificationResult:
    manifest = load_manifest(manifest_path)
    signer = manifest.get("signer", {})
    recorded_signature = signer.get("signature")
    expected_signature = sign_manifest(manifest, secret)
    signature_ok = isinstance(recorded_signature, str) and hmac.compare_digest(recorded_signature, expected_signature)

    file_records = manifest.get("files", [])
    if not isinstance(file_records, list):
        raise ManifestError("Manifest files field must be a list")

    missing_files: list[str] = []
    changed_files: list[str] = []
    unexpected_errors: list[str] = []
    checked_records: list[dict[str, Any]] = []

    for record in file_records:
        if not isinstance(record, dict) or not all(key in record for key in ("path", "size", "sha256")):
            unexpected_errors.append(f"Invalid file record: {record!r}")
            continue
        relative_path = str(record["path"])
        if os.path.isabs(relative_path) or ".." in Path(relative_path).parts:
            unexpected_errors.append(f"Unsafe manifest path: {relative_path}")
            continue

        file_path = (base_dir / relative_path).resolve()
        try:
            file_path.relative_to(base_dir.resolve())
        except ValueError:
            unexpected_errors.append(f"Manifest path escapes base directory: {relative_path}")
            continue

        if not file_path.exists():
            missing_files.append(relative_path)
            continue
        if not file_path.is_file():
            changed_files.append(relative_path)
            continue

        actual_size = file_path.stat().st_size
        actual_sha256 = sha256_file(file_path)
        if actual_size != record["size"] or actual_sha256 != record["sha256"]:
            changed_files.append(relative_path)
        checked_records.append(record)

    expected_root = aggregate_root_hash(file_records)
    root_hash_ok = manifest.get("root_hash") == expected_root
    ok = signature_ok and root_hash_ok and not missing_files and not changed_files and not unexpected_errors
    return VerificationResult(
        ok=ok,
        signature_ok=signature_ok,
        root_hash_ok=root_hash_ok,
        checked_files=len(checked_records),
        missing_files=missing_files,
        changed_files=changed_files,
        unexpected_errors=unexpected_errors,
    )


def inspect_manifest(manifest_path: Path) -> dict[str, Any]:
    manifest = load_manifest(manifest_path)
    files = manifest.get("files", [])
    if not isinstance(files, list):
        raise ManifestError("Manifest files field must be a list")

    total_size = sum(record.get("size", 0) for record in files if isinstance(record, dict))
    return {
        "version": manifest.get("version"),
        "created_at": manifest.get("created_at"),
        "root_hash": manifest.get("root_hash"),
        "signer_id": manifest.get("signer", {}).get("id"),
        "signature_algorithm": manifest.get("signer", {}).get("algorithm"),
        "file_count": len(files),
        "total_size": total_size,
        "paths": [record.get("path") for record in files if isinstance(record, dict)],
    }


def public_summary(manifest: dict[str, Any]) -> dict[str, Any]:
    files = manifest.get("files", [])
    file_count = len(files) if isinstance(files, list) else 0
    total_size = sum(record.get("size", 0) for record in files if isinstance(record, dict))
    return {
        "type": "proofpack.manifest.v1",
        "created_at": manifest.get("created_at"),
        "root_hash": manifest.get("root_hash"),
        "file_count": file_count,
        "total_size": total_size,
        "signer": {
            "id": manifest.get("signer", {}).get("id"),
            "algorithm": manifest.get("signer", {}).get("algorithm"),
            "signature": manifest.get("signer", {}).get("signature"),
        },
    }


def publish_manifest_summary(manifest_path: Path, server_url: str, timeout: float = 10.0) -> dict[str, Any]:
    manifest = load_manifest(manifest_path)
    event = public_summary(manifest)
    url = server_url.rstrip("/") + "/events"
    body = json.dumps(event, sort_keys=True).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "proofpack-chainlog/0.1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response_body = response.read().decode("utf-8")
            if not response_body:
                return {"status": response.status, "url": url}
            try:
                parsed = json.loads(response_body)
            except json.JSONDecodeError:
                parsed = {"body": response_body}
            parsed.setdefault("status", response.status)
            parsed.setdefault("url", url)
            return parsed
    except urllib.error.URLError as exc:
        raise ManifestError(f"Could not publish to Chainlog server: {exc}") from exc
