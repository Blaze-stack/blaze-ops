"""Service primitives used by the CLI and schedulers."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .bundle import BundleWriteResult, write_snapshot_bundle
from .client import ChainlogClient
from .errors import ArchiverError
from .loader import load_events_from_file
from .outputs import build_backup_completed_event, publish_backup_completed
from .retention import RetentionResult, prune_bundles


@dataclass(frozen=True)
class BackupJobResult:
    """Complete result from one backup job run."""

    bundle: BundleWriteResult
    output_event: dict[str, Any]
    output_results: dict[str, Any] = field(default_factory=dict)
    retention: RetentionResult | None = None


def secret_from_env(env_name: str | None) -> str | None:
    """Read a signing secret from an environment variable name."""

    if not env_name:
        return None
    value = os.environ.get(env_name)
    if not value:
        raise ArchiverError(f"HMAC signing is configured but environment variable {env_name} is not set")
    return value


def load_job_events(
    *,
    source_file: str | None,
    feed_url: str | None,
    client: ChainlogClient,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Load events from exactly one configured source."""

    if bool(source_file) == bool(feed_url):
        raise ArchiverError("configure exactly one source: source_file or feed_url")
    if source_file:
        return load_events_from_file(source_file), {"type": "file", "uri": str(Path(source_file))}
    assert feed_url is not None
    return client.fetch_events(feed_url), {"type": "url", "uri": feed_url}


def run_backup_job(
    *,
    archive_dir: str,
    source_file: str | None = None,
    feed_url: str | None = None,
    hmac_secret_env: str | None = None,
    signing_key_id: str | None = None,
    publish_url: str | None = None,
    publish_jsonl: str | None = None,
    retention_keep_last: int | None = None,
    retention_max_age_days: int | None = None,
    prune_after_backup: bool = False,
    request_timeout_seconds: float = 30.0,
    client: ChainlogClient | None = None,
) -> BackupJobResult:
    """Run one backup from source loading through optional output publishing."""

    if not archive_dir:
        raise ArchiverError("archive_dir is required")
    chainlog_client = client or ChainlogClient(timeout_seconds=request_timeout_seconds)
    events, source = load_job_events(source_file=source_file, feed_url=feed_url, client=chainlog_client)
    hmac_secret = secret_from_env(hmac_secret_env)
    bundle = write_snapshot_bundle(
        events=events,
        archive_dir=archive_dir,
        source=source,
        hmac_secret=hmac_secret,
        signing_key_id=signing_key_id,
    )
    output_event = build_backup_completed_event(
        manifest=bundle.manifest,
        bundle_path=bundle.bundle_path,
        bundle_sha256=bundle.bundle_sha256,
    )
    output_results = publish_backup_completed(
        publish_url=publish_url,
        jsonl_path=publish_jsonl,
        event=output_event,
        client=chainlog_client,
    )
    retention = None
    if prune_after_backup:
        retention = prune_bundles(
            archive_dir,
            keep_last=retention_keep_last,
            max_age_days=retention_max_age_days,
            dry_run=False,
        )
    return BackupJobResult(
        bundle=bundle,
        output_event=output_event,
        output_results=output_results,
        retention=retention,
    )
