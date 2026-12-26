from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from .client import ChainlogClient, ChainlogClientError
from .events import ChainlogEvent, file_artifact
from .verifier import verify_chain_links


def load_metadata(raw: str) -> dict[str, Any]:
    if not raw.strip():
        return {}
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("--metadata-json must decode to an object")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Chainlog SDK command line client.")
    parser.add_argument("--url", required=True, help="Chainlog base URL.")
    parser.add_argument("--token", default=os.environ.get("CHAINLOG_TOKEN"), help="Bearer token. Defaults to CHAINLOG_TOKEN.")
    parser.add_argument("--timeout", type=float, default=10.0)

    commands = parser.add_subparsers(dest="command", required=True)

    append = commands.add_parser("append", help="Append an event to Chainlog.")
    append.add_argument("--kind", required=True)
    append.add_argument("--message", required=True)
    append.add_argument("--actor", default=os.environ.get("USER") or os.environ.get("USERNAME") or "unknown")
    append.add_argument("--metadata-json", default="{}")
    append.add_argument("--file", action="append", default=[], help="File to hash into artifact metadata. May repeat.")

    events = commands.add_parser("events", help="List recent events.")
    events.add_argument("--limit", type=int, default=25)
    events.add_argument("--kind", default=None)
    events.add_argument("--json", action="store_true")

    verify = commands.add_parser("verify", help="Fetch events and verify hash-link continuity.")
    verify.add_argument("--limit", type=int, default=250)
    verify.add_argument("--json", action="store_true")
    verify.add_argument("--newest-first", action="store_true")
    verify.add_argument("--chronological", action="store_true")

    commands.add_parser("health", help="Call GET /health.")
    commands.add_parser("server-verify", help="Call GET /verify.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    client = ChainlogClient(args.url, token=args.token, timeout=args.timeout)

    try:
        if args.command == "append":
            metadata = load_metadata(args.metadata_json)
            artifacts = [file_artifact(path) for path in args.file]
            event = ChainlogEvent(
                kind=args.kind,
                message=args.message,
                actor=args.actor,
                metadata=metadata,
                artifacts=artifacts,
            )
            print(json.dumps(client.append(event), indent=2, sort_keys=True))
            return 0

        if args.command == "events":
            events = client.events(limit=args.limit, kind=args.kind)
            if args.json:
                print(json.dumps({"events": events}, indent=2, sort_keys=True))
            else:
                print(render_events(events))
            return 0

        if args.command == "verify":
            orientation = None
            if args.newest_first and args.chronological:
                raise ValueError("choose only one of --newest-first or --chronological")
            if args.newest_first:
                orientation = True
            if args.chronological:
                orientation = False
            result = verify_chain_links(client.events(limit=args.limit), newest_first=orientation)
            if args.json:
                print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
            else:
                print(render_verification(result.to_dict()))
            return 0 if result.ok else 2

        if args.command == "health":
            print(json.dumps(client.health(), indent=2, sort_keys=True))
            return 0

        if args.command == "server-verify":
            print(json.dumps(client.verify(), indent=2, sort_keys=True))
            return 0

    except (ChainlogClientError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"chainlog-sdk: {exc}", file=sys.stderr)
        return 1

    parser.error("unknown command")
    return 2


def render_events(events: list[dict[str, Any]]) -> str:
    if not events:
        return "No events."

    lines = []
    for event in events:
        created = event.get("created_at") or event.get("timestamp") or "-"
        kind = event.get("kind") or event.get("type") or "event"
        message = event.get("message") or event.get("summary") or ""
        hash_value = event.get("hash") or event.get("head_hash") or ""
        short_hash = str(hash_value)[:12] if hash_value else "-"
        lines.append(f"{created}  {kind:<22} {short_hash:<12} {message}")
    return "\n".join(lines)


def render_verification(result: dict[str, Any]) -> str:
    status = "OK" if result["ok"] else "FAILED"
    return (
        f"{status}: {result['event_count']} events, {result['checked_links']} checked links, "
        f"orientation={result['orientation']}, missing_hashes={result['missing_hashes']}, "
        f"mismatches={len(result['mismatches'])}"
    )

