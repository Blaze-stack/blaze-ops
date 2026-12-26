from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Callable

from .clients import ChainlogClient, ClientError, MeshRelayClient
from .config import ConfigError, load_config
from .filters import filter_items
from .render import (
    DEFAULT_EVENT_COLUMNS,
    DEFAULT_MESSAGE_COLUMNS,
    DEFAULT_ROOM_COLUMNS,
    render_items,
    render_json,
    render_verification,
)
from .verifier import verify_chain


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chainmesh",
        description="Terminal dashboard/client for Chainlog and Mesh Relay.",
    )
    parser.add_argument("--config", help="Path to chainmesh JSON config.")
    parser.add_argument("--profile", help="Profile name from config.")
    parser.add_argument("--json", action="store_true", help="Render command output as JSON when applicable.")

    subparsers = parser.add_subparsers(dest="command", required=True)

    events = subparsers.add_parser("events", help="Fetch Chainlog events.")
    add_fetch_options(events)
    events.add_argument("--columns", help="Comma-separated table columns.")

    rooms = subparsers.add_parser("rooms", help="List Mesh Relay rooms.")
    rooms.add_argument("--columns", help="Comma-separated table columns.")

    messages = subparsers.add_parser("messages", help="Fetch Mesh Relay room messages.")
    messages.add_argument("room", help="Mesh Relay room name or id.")
    add_fetch_options(messages)
    messages.add_argument("--columns", help="Comma-separated table columns.")

    verify = subparsers.add_parser("verify", help="Verify hash-chain continuity.")
    verify.add_argument("--source", choices=("chainlog", "mesh"), default="chainlog")
    verify.add_argument("--room", help="Mesh room to verify when --source mesh is used.")
    verify.add_argument("--file", help="Read exported JSON records instead of HTTP.")
    verify.add_argument("--limit", type=positive_int, help="Limit records fetched over HTTP.")
    verify.add_argument("--since", help="Pass a since value to the HTTP endpoint.")

    post = subparsers.add_parser("post", help="Post a Mesh Relay message.")
    post.add_argument("room", help="Mesh Relay room name or id.")
    post.add_argument("message", help="Message text to post.")
    post.add_argument("--author", help="Optional author field.")
    post.add_argument("--metadata-json", help="Optional JSON object included as metadata.")
    post.add_argument("--dry-run", action="store_true", help="Build and show the payload without sending.")

    watch = subparsers.add_parser("watch", help="Poll Chainlog or Mesh Relay and print new records.")
    watch.add_argument("--source", choices=("chainlog", "mesh"), default="chainlog")
    watch.add_argument("--room", help="Mesh room to watch when --source mesh is used.")
    watch.add_argument("--interval", type=positive_float, default=5.0, help="Polling interval in seconds.")
    watch.add_argument("--limit", type=positive_int, default=25, help="Records fetched per poll.")
    watch.add_argument("--search", help="Local case-insensitive search.")
    watch.add_argument("--field", action="append", dest="fields", help="Field path to search. Repeatable.")
    watch.add_argument(
        "--iterations",
        type=positive_int,
        help="Stop after N polling iterations. Useful for scripts and tests.",
    )

    return parser


def add_fetch_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--limit", type=positive_int, help="Limit records requested or rendered.")
    parser.add_argument("--since", help="Pass a since value to the HTTP endpoint and local time filter.")
    parser.add_argument("--until", help="Apply a local until time filter.")
    parser.add_argument("--search", help="Local case-insensitive search.")
    parser.add_argument("--field", action="append", dest="fields", help="Field path to search. Repeatable.")


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be positive")
    return parsed


def positive_float(value: str) -> float:
    parsed = float(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be positive")
    return parsed


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        output = run(args)
    except (ConfigError, ClientError, ValueError) as exc:
        print(f"chainmesh: error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130
    if output is not None:
        print(output)
    return 0


def run(args: argparse.Namespace) -> str | None:
    if args.command == "verify" and args.file:
        records = load_records_file(args.file)
        report = verify_chain(records)
        return render_json(report_to_dict(report)) if args.json else render_verification(report)

    profile = load_config(args.config).profile(args.profile)

    if args.command == "events":
        client = ChainlogClient(profile.require_chainlog())
        records = client.events(limit=args.limit, since=args.since)
        records = filter_items(
            records,
            query=args.search,
            fields=args.fields,
            since=args.since,
            until=args.until,
            limit=args.limit,
        )
        if args.json:
            return render_json(records)
        columns = parse_columns(args.columns) or list(DEFAULT_EVENT_COLUMNS)
        return render_items("Chainlog events", records, columns=columns)

    if args.command == "rooms":
        client = MeshRelayClient(profile.require_mesh())
        records = client.rooms()
        if args.json:
            return render_json(records)
        columns = parse_columns(args.columns) or list(DEFAULT_ROOM_COLUMNS)
        return render_items("Mesh rooms", records, columns=columns)

    if args.command == "messages":
        client = MeshRelayClient(profile.require_mesh())
        records = client.messages(args.room, limit=args.limit, since=args.since)
        records = filter_items(
            records,
            query=args.search,
            fields=args.fields,
            since=args.since,
            until=args.until,
            limit=args.limit,
        )
        if args.json:
            return render_json(records)
        columns = parse_columns(args.columns) or list(DEFAULT_MESSAGE_COLUMNS)
        return render_items(f"Mesh messages: {args.room}", records, columns=columns)

    if args.command == "verify":
        records = fetch_verify_records(args, profile)
        report = verify_chain(records)
        return render_json(report_to_dict(report)) if args.json else render_verification(report)

    if args.command == "post":
        metadata = parse_metadata(args.metadata_json)
        if args.dry_run:
            payload: dict[str, Any] = {"room": args.room, "text": args.message}
            if args.author:
                payload["author"] = args.author
            if metadata:
                payload["metadata"] = metadata
            return render_json({"dry_run": True, "payload": payload})
        client = MeshRelayClient(profile.require_mesh())
        response = client.post_message(args.room, args.message, author=args.author, metadata=metadata)
        if args.json:
            return render_json(response)
        return render_items("Post response", [response], columns=list(response.keys())[:6] or ["status"])

    if args.command == "watch":
        return run_watch(args, profile)

    raise ValueError(f"Unknown command: {args.command}")


def fetch_verify_records(args: argparse.Namespace, profile: Any) -> list[dict[str, Any]]:
    if args.source == "chainlog":
        return ChainlogClient(profile.require_chainlog()).events(limit=args.limit, since=args.since)
    if not args.room:
        raise ValueError("--room is required when verifying mesh messages")
    return MeshRelayClient(profile.require_mesh()).messages(args.room, limit=args.limit, since=args.since)


def run_watch(
    args: argparse.Namespace,
    profile: Any,
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    seen: set[str] = set()
    iteration = 0
    while True:
        iteration += 1
        if args.source == "chainlog":
            records = ChainlogClient(profile.require_chainlog()).events(limit=args.limit)
            title = "Chainlog events"
            columns = list(DEFAULT_EVENT_COLUMNS)
        else:
            if not args.room:
                raise ValueError("--room is required when watching mesh messages")
            records = MeshRelayClient(profile.require_mesh()).messages(args.room, limit=args.limit)
            title = f"Mesh messages: {args.room}"
            columns = list(DEFAULT_MESSAGE_COLUMNS)

        records = filter_items(records, query=args.search, fields=args.fields)
        fresh = [record for record in records if record_identity(record) not in seen]
        for record in fresh:
            seen.add(record_identity(record))
        if fresh:
            print(render_items(title, fresh, columns=columns))
        if args.iterations and iteration >= args.iterations:
            return None
        sleep(args.interval)


def load_records_file(path: str) -> list[dict[str, Any]]:
    value = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if isinstance(value, list):
        return [record if isinstance(record, dict) else {"value": record} for record in value]
    if isinstance(value, dict):
        for key in ("events", "messages", "items", "data", "results"):
            records = value.get(key)
            if isinstance(records, list):
                return [record if isinstance(record, dict) else {"value": record} for record in records]
        return [value]
    raise ValueError("Record file must contain a JSON object or array")


def parse_columns(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def parse_metadata(value: str | None) -> dict[str, Any] | None:
    if not value:
        return None
    parsed = json.loads(value)
    if not isinstance(parsed, dict):
        raise ValueError("--metadata-json must decode to an object")
    return parsed


def report_to_dict(report: Any) -> dict[str, Any]:
    return {
        "ok": report.ok,
        "scanned": report.scanned,
        "checked": report.checked,
        "gaps": [gap.__dict__ for gap in report.gaps],
        "duplicates": report.duplicates,
        "missing_hash_indexes": report.missing_hash_indexes,
        "missing_prev_indexes": report.missing_prev_indexes,
        "first_hash": report.first_hash,
        "last_hash": report.last_hash,
    }


def record_identity(record: dict[str, Any]) -> str:
    for key in ("hash", "event_hash", "message_hash", "id", "message_id", "event_id"):
        if key in record and record[key] is not None:
            return f"{key}:{record[key]}"
    return json.dumps(record, sort_keys=True, default=str)
