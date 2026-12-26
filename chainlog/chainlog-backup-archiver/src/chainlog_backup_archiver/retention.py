"""Retention listing and pruning for archive directories."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .bundle import BUNDLE_PREFIX, BUNDLE_SUFFIX
from .errors import ArchiverError


@dataclass(frozen=True)
class SnapshotBundle:
    """A snapshot bundle found in an archive directory."""

    path: Path
    mtime: datetime
    size_bytes: int


@dataclass(frozen=True)
class RetentionResult:
    """Result returned by a retention prune run."""

    archive_dir: Path
    dry_run: bool
    deleted: list[Path] = field(default_factory=list)
    candidates: list[Path] = field(default_factory=list)


def _archive_root(archive_dir: str | Path) -> Path:
    root = Path(archive_dir).expanduser().resolve()
    if not root.is_dir():
        raise ArchiverError(f"archive directory does not exist: {root}")
    return root


def _is_snapshot_name(path: Path) -> bool:
    return path.name.startswith(BUNDLE_PREFIX) and path.name.endswith(BUNDLE_SUFFIX)


def list_snapshot_bundles(archive_dir: str | Path) -> list[SnapshotBundle]:
    """List snapshot bundles directly under an archive directory."""

    root = _archive_root(archive_dir)
    bundles: list[SnapshotBundle] = []
    for path in root.iterdir():
        if not path.is_file() or not _is_snapshot_name(path):
            continue
        stat = path.stat()
        bundles.append(
            SnapshotBundle(
                path=path,
                mtime=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
                size_bytes=stat.st_size,
            )
        )
    return sorted(bundles, key=lambda item: (item.mtime, item.path.name))


def _assert_inside_archive(root: Path, candidate: Path) -> None:
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root):
        raise ArchiverError(f"refusing to prune path outside archive directory: {candidate}")


def prune_bundles(
    archive_dir: str | Path,
    *,
    keep_last: int | None = None,
    max_age_days: int | None = None,
    dry_run: bool = False,
    now: datetime | None = None,
) -> RetentionResult:
    """Prune old snapshot files inside archive_dir only."""

    if keep_last is not None and keep_last < 0:
        raise ArchiverError("keep_last must be zero or greater")
    if max_age_days is not None and max_age_days < 0:
        raise ArchiverError("max_age_days must be zero or greater")

    root = _archive_root(archive_dir)
    bundles = list_snapshot_bundles(root)
    selected: set[Path] = set()

    if keep_last is not None:
        selected.update(bundle.path for bundle in bundles[: max(0, len(bundles) - keep_last)])

    if max_age_days is not None:
        cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=max_age_days)
        selected.update(bundle.path for bundle in bundles if bundle.mtime < cutoff)

    if keep_last:
        protected = {bundle.path for bundle in bundles[-keep_last:]}
        selected.difference_update(protected)

    candidates = sorted(selected, key=lambda path: path.name)
    deleted: list[Path] = []
    for candidate in candidates:
        _assert_inside_archive(root, candidate)
        if not _is_snapshot_name(candidate):
            raise ArchiverError(f"refusing to prune non-snapshot file: {candidate}")
        if not dry_run:
            candidate.unlink()
            deleted.append(candidate)

    return RetentionResult(
        archive_dir=root,
        dry_run=dry_run,
        candidates=candidates,
        deleted=deleted,
    )
