"""Command-line entrypoint for repo-pulse-chainlog."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from .audit import audit_repo
from .config import AppConfig, default_config, load_config, repo_from_slug
from .events import assert_public_safe_event, build_repo_pulse_event
from .github import GitHubClient
from .outputs import EventPublisher
from .store import HistoryStore


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "once":
            config = _load_config_for_args(args)
            summary = run_once(config, extra_repos=args.repo)
            _print_once_summary(summary)
            return 0
        if args.command == "loop":
            config = _load_config_for_args(args)
            run_loop(config, interval=args.interval, max_runs=args.max_runs, extra_repos=args.repo)
            return 0
        if args.command == "export":
            config = _load_config_for_args(args)
            data = export_history(config, kind=args.kind, limit=args.limit)
            print(json.dumps(data, indent=2, sort_keys=True))
            return 0
    except Exception as exc:
        print(f"repo-pulse-chainlog: {exc}", file=sys.stderr)
        return 1
    parser.print_help()
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="repo-pulse-chainlog",
        description="Read-only GitHub repo pulse auditor with Chainlog, Discord, SQLite, and JSON outputs.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    once = subparsers.add_parser("once", help="audit repositories once")
    _add_common_config_args(once)

    loop = subparsers.add_parser("loop", help="audit repositories on an interval")
    _add_common_config_args(loop)
    loop.add_argument("--interval", type=int, default=None, help="seconds between runs")
    loop.add_argument("--max-runs", type=int, default=None, help="stop after this many loop iterations")

    export = subparsers.add_parser("export", help="export local history")
    export.add_argument("--config", default="config.json", help="path to config JSON")
    export.add_argument("--kind", choices=["metrics", "events"], default="metrics")
    export.add_argument("--limit", type=int, default=50)
    return parser


def run_once(
    config: AppConfig,
    *,
    extra_repos: list[str] | None = None,
    client: GitHubClient | None = None,
    publisher: EventPublisher | None = None,
    store: HistoryStore | None = None,
    now: datetime | None = None,
) -> dict[str, object]:
    effective_config = _with_extra_repos(config, extra_repos)
    if not effective_config.repos:
        raise ValueError("No repositories configured. Add repos to config or pass --repo owner/name.")

    token = os.getenv(effective_config.github.token_env)
    github_client = client or GitHubClient(
        token=token,
        base_url=effective_config.github.base_url,
        timeout_seconds=effective_config.github.timeout_seconds,
    )
    observed_at = now or datetime.now(timezone.utc)
    metrics = [audit_repo(github_client, target, effective_config.defaults, now=observed_at) for target in effective_config.repos]
    events = [build_repo_pulse_event(item) for item in metrics]
    for event in events:
        assert_public_safe_event(event)

    run_id = str(uuid.uuid4())
    history = store or HistoryStore(
        sqlite_path=effective_config.history.sqlite_path,
        json_path=effective_config.history.json_path,
    )
    history.save_run(run_id=run_id, metrics=metrics, events=events)

    event_publisher = publisher or EventPublisher(
        effective_config.outputs,
        env=os.environ,
        timeout_seconds=effective_config.github.timeout_seconds,
    )
    destinations = event_publisher.publish(events)
    return {
        "run_id": run_id,
        "metrics": metrics,
        "events": events,
        "destinations": destinations,
        "sqlite_path": str(effective_config.history.sqlite_path),
    }


def run_loop(
    config: AppConfig,
    *,
    interval: int | None = None,
    max_runs: int | None = None,
    extra_repos: list[str] | None = None,
) -> None:
    delay = interval if interval is not None else config.loop.interval_seconds
    runs = 0
    while True:
        summary = run_once(config, extra_repos=extra_repos)
        _print_once_summary(summary)
        runs += 1
        if max_runs is not None and runs >= max_runs:
            return
        time.sleep(delay)


def export_history(config: AppConfig, *, kind: str, limit: int) -> list[dict[str, object]]:
    store = HistoryStore(sqlite_path=config.history.sqlite_path, json_path=config.history.json_path)
    return store.export(kind=kind, limit=limit)


def _add_common_config_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", default="config.json", help="path to config JSON")
    parser.add_argument("--repo", action="append", default=[], help="owner/name repository; may be repeated")


def _load_config_for_args(args: argparse.Namespace) -> AppConfig:
    path = Path(args.config)
    if path.exists():
        return load_config(path)
    if getattr(args, "repo", None):
        return default_config(Path.cwd())
    raise FileNotFoundError(f"Config file not found: {path}")


def _with_extra_repos(config: AppConfig, extra_repos: list[str] | None) -> AppConfig:
    if not extra_repos:
        return config
    repos = list(config.repos)
    repos.extend(repo_from_slug(slug) for slug in extra_repos)
    return config.with_repos(repos)


def _print_once_summary(summary: dict[str, object]) -> None:
    metrics = summary["metrics"]
    destinations = summary["destinations"]
    print(f"repo-pulse-chainlog: audited {len(metrics)} repo(s)")
    for item in metrics:
        print(
            "  "
            f"{item.full_name} risk={item.risk} "
            f"issues={item.open_issues} prs={item.open_pull_requests} "
            f"recent_commits={item.recent_commits} stale_branches={len(item.stale_branches)} "
            f"workflow={item.workflow.conclusion or 'unavailable'}"
        )
    print(f"  history={summary['sqlite_path']}")
    if destinations:
        print(f"  outputs={', '.join(destinations)}")
    else:
        print("  outputs=none")


if __name__ == "__main__":
    raise SystemExit(main())
