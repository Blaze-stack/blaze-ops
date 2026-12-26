"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, TextIO

from . import __version__
from .bundle import read_bundle_manifest
from .config import ArchiveConfig, load_config, value_from_cli
from .errors import ArchiverError
from .retention import list_snapshot_bundles, prune_bundles
from .service import run_backup_job, secret_from_env
from .verifier import verify_bundle


def _add_config(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", help="Path to a JSON config file.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chainlog-backup-archiver",
        description="Back up public Chainlog event feeds into verifiable compressed snapshots.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    backup = subparsers.add_parser("backup", help="Create a compressed snapshot bundle.")
    _add_config(backup)
    backup.add_argument("--archive-dir", help="Directory that will receive snapshot bundles.")
    backup.add_argument("--source-file", help="Local Chainlog events JSON or JSONL file.")
    backup.add_argument("--feed-url", help="Public Chainlog JSON feed URL.")
    backup.add_argument("--hmac-secret-env", help="Environment variable containing HMAC signing secret.")
    backup.add_argument("--signing-key-id", help="Non-secret identifier for the HMAC key.")
    backup.add_argument("--publish-url", help="Optional Chainlog endpoint for backup.completed events.")
    backup.add_argument("--publish-jsonl", help="Optional JSONL file for backup.completed events.")
    backup.add_argument("--retention-keep-last", type=int, help="Keep at least the newest N bundles when pruning.")
    backup.add_argument("--retention-max-age-days", type=int, help="Prune bundles older than N days after backup.")
    backup.add_argument("--prune-after-backup", action="store_true", help="Run retention pruning after backup.")
    backup.add_argument("--timeout", type=float, help="HTTP request timeout in seconds.")
    backup.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    verify = subparsers.add_parser("verify", help="Verify one or more snapshot bundles.")
    _add_config(verify)
    verify.add_argument("bundles", nargs="+", help="Bundle path(s) to verify.")
    verify.add_argument("--hmac-secret-env", help="Environment variable containing HMAC verification secret.")
    verify.add_argument("--require-signature", action="store_true", help="Fail when a bundle is unsigned or unchecked.")
    verify.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    prune = subparsers.add_parser("prune", help="Apply retention pruning in an archive directory.")
    _add_config(prune)
    prune.add_argument("--archive-dir", help="Archive directory to prune.")
    prune.add_argument("--keep-last", type=int, help="Keep at least the newest N bundles.")
    prune.add_argument("--max-age-days", type=int, help="Prune bundles older than N days.")
    prune.add_argument("--dry-run", action="store_true", help="Print candidates without deleting files.")
    prune.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    list_cmd = subparsers.add_parser("list", help="List snapshot bundles in an archive directory.")
    _add_config(list_cmd)
    list_cmd.add_argument("--archive-dir", help="Archive directory to inspect.")
    list_cmd.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    return parser


def _print_json(stdout: TextIO, payload: Any) -> None:
    stdout.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def _backup(args: argparse.Namespace, config: ArchiveConfig, stdout: TextIO) -> int:
    archive_dir = value_from_cli(args.archive_dir, config.archive_dir)
    source_file = value_from_cli(args.source_file, config.source_file)
    feed_url = value_from_cli(args.feed_url, config.feed_url)
    hmac_secret_env = value_from_cli(args.hmac_secret_env, config.hmac_secret_env)
    signing_key_id = value_from_cli(args.signing_key_id, config.signing_key_id)
    publish_url = value_from_cli(args.publish_url, config.publish_url)
    publish_jsonl = value_from_cli(args.publish_jsonl, config.publish_jsonl)
    keep_last = value_from_cli(args.retention_keep_last, config.retention_keep_last)
    max_age_days = value_from_cli(args.retention_max_age_days, config.retention_max_age_days)
    timeout = value_from_cli(args.timeout, config.request_timeout_seconds)
    result = run_backup_job(
        archive_dir=archive_dir,
        source_file=source_file,
        feed_url=feed_url,
        hmac_secret_env=hmac_secret_env,
        signing_key_id=signing_key_id,
        publish_url=publish_url,
        publish_jsonl=publish_jsonl,
        retention_keep_last=keep_last,
        retention_max_age_days=max_age_days,
        prune_after_backup=args.prune_after_backup,
        request_timeout_seconds=timeout,
    )
    payload = {
        "bundle_path": str(result.bundle.bundle_path),
        "bundle_sha256": result.bundle.bundle_sha256,
        "event_count": result.bundle.manifest["events"]["count"],
        "signed": "signing" in result.bundle.manifest,
        "outputs": result.output_results,
        "retention_deleted": [str(path) for path in result.retention.deleted] if result.retention else [],
    }
    if args.json:
        _print_json(stdout, payload)
    else:
        stdout.write(f"created {payload['bundle_path']}\n")
        stdout.write(f"events: {payload['event_count']}\n")
        stdout.write(f"bundle_sha256: {payload['bundle_sha256']}\n")
        stdout.write(f"signed: {payload['signed']}\n")
    return 0


def _verify(args: argparse.Namespace, config: ArchiveConfig, stdout: TextIO) -> int:
    hmac_secret_env = value_from_cli(args.hmac_secret_env, config.hmac_secret_env)
    hmac_secret = secret_from_env(hmac_secret_env) if hmac_secret_env else None
    results = [
        verify_bundle(path, hmac_secret=hmac_secret, require_signature=args.require_signature)
        for path in args.bundles
    ]
    if args.json:
        _print_json(stdout, [result.as_dict() for result in results])
    else:
        for result in results:
            status = "ok" if result.ok else "failed"
            stdout.write(f"{result.bundle_path}: {status}; events={result.event_count}\n")
            for warning in result.warnings:
                stdout.write(f"warning: {warning}\n")
            for issue in result.issues:
                stdout.write(f"issue: {issue}\n")
    return 0 if all(result.ok for result in results) else 1


def _prune(args: argparse.Namespace, config: ArchiveConfig, stdout: TextIO) -> int:
    archive_dir = value_from_cli(args.archive_dir, config.archive_dir)
    keep_last = value_from_cli(args.keep_last, config.retention_keep_last)
    max_age_days = value_from_cli(args.max_age_days, config.retention_max_age_days)
    if not archive_dir:
        raise ArchiverError("archive_dir is required")
    result = prune_bundles(
        archive_dir,
        keep_last=keep_last,
        max_age_days=max_age_days,
        dry_run=args.dry_run,
    )
    payload = {
        "archive_dir": str(result.archive_dir),
        "dry_run": result.dry_run,
        "candidates": [str(path) for path in result.candidates],
        "deleted": [str(path) for path in result.deleted],
    }
    if args.json:
        _print_json(stdout, payload)
    else:
        verb = "would delete" if result.dry_run else "deleted"
        stdout.write(f"{verb}: {len(result.candidates if result.dry_run else result.deleted)} bundle(s)\n")
        for path in result.candidates:
            stdout.write(f"{path}\n")
    return 0


def _list(args: argparse.Namespace, config: ArchiveConfig, stdout: TextIO) -> int:
    archive_dir = value_from_cli(args.archive_dir, config.archive_dir)
    if not archive_dir:
        raise ArchiverError("archive_dir is required")
    rows: list[dict[str, Any]] = []
    for bundle in list_snapshot_bundles(archive_dir):
        row: dict[str, Any] = {
            "path": str(bundle.path),
            "mtime": bundle.mtime.isoformat(),
            "size_bytes": bundle.size_bytes,
        }
        try:
            manifest = read_bundle_manifest(bundle.path)
            events = manifest.get("events") if isinstance(manifest.get("events"), dict) else {}
            row.update(
                {
                    "created_at": manifest.get("created_at"),
                    "event_count": events.get("count"),
                    "signed": "signing" in manifest,
                }
            )
        except ArchiverError as exc:
            row["error"] = str(exc)
        rows.append(row)
    if args.json:
        _print_json(stdout, rows)
    else:
        for row in rows:
            suffix = f" events={row.get('event_count')} signed={row.get('signed')}"
            stdout.write(f"{row['path']}{suffix}\n")
    return 0


def main(argv: list[str] | None = None, stdout: TextIO | None = None, stderr: TextIO | None = None) -> int:
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        if args.command == "backup":
            return _backup(args, config, stdout)
        if args.command == "verify":
            return _verify(args, config, stdout)
        if args.command == "prune":
            return _prune(args, config, stdout)
        if args.command == "list":
            return _list(args, config, stdout)
    except ArchiverError as exc:
        stderr.write(f"error: {exc}\n")
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
