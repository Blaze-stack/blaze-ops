#!/usr/bin/env python3
"""Post public-safe GitHub Action events to Chainlog Server."""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urljoin


def parse_metadata(raw: str | None) -> dict[str, Any]:
    if raw is None or raw.strip() == "":
        return {}

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"metadata-json must be valid JSON: {exc.msg}") from exc

    if not isinstance(parsed, dict):
        raise ValueError("metadata-json must decode to a JSON object")

    return parsed


def parse_file_specs(raw: str | None) -> list[str]:
    if raw is None:
        return []

    parts = re.split(r"[\n,]+", raw)
    return [part.strip() for part in parts if part.strip()]


def expand_files(raw: str | None, cwd: Path | None = None) -> tuple[list[Path], list[str]]:
    base = cwd or Path.cwd()
    seen: set[Path] = set()
    matches: list[Path] = []
    unmatched: list[str] = []

    for spec in parse_file_specs(raw):
        found = [
            Path(path).resolve()
            for path in glob.glob(str(base / spec), recursive=True)
            if Path(path).is_file()
        ]

        if not found:
            candidate = (base / spec).resolve()
            if candidate.is_file():
                found = [candidate]
            else:
                unmatched.append(spec)
                continue

        for path in sorted(found):
            if path not in seen:
                seen.add(path)
                matches.append(path)

    return matches, unmatched


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_files(raw: str | None, cwd: Path | None = None) -> tuple[list[dict[str, Any]], list[str]]:
    base = (cwd or Path.cwd()).resolve()
    paths, unmatched = expand_files(raw, base)
    artifacts: list[dict[str, Any]] = []

    for path in paths:
        try:
            display_path = path.relative_to(base).as_posix()
        except ValueError:
            display_path = path.name

        artifacts.append(
            {
                "path": display_path,
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
        )

    return artifacts, unmatched


def github_context(env: dict[str, str] | None = None) -> dict[str, str]:
    source = env or os.environ
    fields = {
        "repository": "GITHUB_REPOSITORY",
        "workflow": "GITHUB_WORKFLOW",
        "run_id": "GITHUB_RUN_ID",
        "run_number": "GITHUB_RUN_NUMBER",
        "run_attempt": "GITHUB_RUN_ATTEMPT",
        "job": "GITHUB_JOB",
        "ref": "GITHUB_REF",
        "sha": "GITHUB_SHA",
        "event_name": "GITHUB_EVENT_NAME",
        "server_url": "GITHUB_SERVER_URL",
    }

    return {
        key: source[value]
        for key, value in fields.items()
        if source.get(value)
    }


def build_event(
    kind: str,
    message: str,
    actor: str,
    metadata: dict[str, Any],
    artifacts: list[dict[str, Any]],
    unmatched_files: list[str] | None = None,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    if not kind.strip():
        raise ValueError("kind is required")
    if not message.strip():
        raise ValueError("message is required")

    event: dict[str, Any] = {
        "kind": kind.strip(),
        "message": message.strip(),
        "actor": actor.strip() or "unknown",
        "metadata": metadata,
        "artifacts": artifacts,
        "source": "github-actions",
        "github": github_context(env),
        "created_at": int(time.time()),
    }

    if unmatched_files:
        event["unmatched_files"] = unmatched_files

    return event


def chainlog_events_url(chainlog_url: str) -> str:
    if not chainlog_url.strip():
        raise ValueError("chainlog-url is required")
    return urljoin(chainlog_url.rstrip("/") + "/", "events")


def post_event(chainlog_url: str, event: dict[str, Any], token: str | None = None) -> tuple[int, str]:
    body = json.dumps(event, separators=(",", ":")).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "chainlog-github-action/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(
        chainlog_events_url(chainlog_url),
        data=body,
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read(2048).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        response_body = exc.read(2048).decode("utf-8", errors="replace")
        raise RuntimeError(f"Chainlog post failed with HTTP {exc.code}: {response_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Chainlog post failed: {exc.reason}") from exc


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Post a Chainlog event.")
    parser.add_argument("--chainlog-url", required=True)
    parser.add_argument("--kind", required=True)
    parser.add_argument("--message", required=True)
    parser.add_argument("--actor", default=os.environ.get("GITHUB_ACTOR", "unknown"))
    parser.add_argument("--metadata-json", default="{}")
    parser.add_argument("--files", default="")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        metadata = parse_metadata(args.metadata_json)
        artifacts, unmatched = hash_files(args.files)
        event = build_event(
            kind=args.kind,
            message=args.message,
            actor=args.actor,
            metadata=metadata,
            artifacts=artifacts,
            unmatched_files=unmatched,
        )
        status, _ = post_event(args.chainlog_url, event, os.environ.get("CHAINLOG_TOKEN"))
    except Exception as exc:
        print(f"chainlog-github-action: {exc}", file=sys.stderr)
        return 1

    if unmatched:
        print(
            "chainlog-github-action: skipped unmatched file patterns: "
            + ", ".join(unmatched),
            file=sys.stderr,
        )
    print(f"chainlog-github-action: posted event to Chainlog Server (HTTP {status})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
