from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

from .config import ConfigError, load_config
from .service import BridgeService, ServiceStats
from .store import DedupeStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mesh-room-bridge",
        description="Bridge public-safe Mesh Relay room activity to Chainlog, Discord, and JSONL.",
    )
    parser.add_argument(
        "--config",
        default=os.environ.get("MESH_ROOM_BRIDGE_CONFIG", "config.json"),
        help="Path to config JSON. Defaults to MESH_ROOM_BRIDGE_CONFIG or config.json.",
    )

    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("validate", help="Validate configuration and exit.")
    subcommands.add_parser("once", help="Run one polling pass.")

    loop = subcommands.add_parser("loop", help="Run continuously.")
    loop.add_argument("--interval", type=float, default=None, help="Override poll interval in seconds.")
    loop.add_argument("--max-iterations", type=int, default=None, help="Stop after this many iterations.")

    export = subcommands.add_parser("export", help="Export local SQLite history as JSONL.")
    export.add_argument("--output", default=None, help="Optional output JSONL path. Defaults to stdout.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        if args.command == "validate":
            print(f"Config OK: {config.config_path}")
            return 0
        if args.command == "export":
            store = DedupeStore(config.outputs.sqlite_path)
            text = store.export_jsonl(args.output)
            if args.output:
                count = len([line for line in text.splitlines() if line.strip()])
                print(f"Exported {count} events to {Path(args.output).resolve()}")
            else:
                sys.stdout.write(text)
            return 0

        service = BridgeService.from_config(config)
        if args.command == "once":
            stats = service.run_once()
        elif args.command == "loop":
            stats = service.run_forever(interval_seconds=args.interval, max_iterations=args.max_iterations)
        else:
            parser.error("unknown command")
            return 2
        print(_format_stats(stats))
        return 0 if stats.ok else 1
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted", file=sys.stderr)
        return 130


def _format_stats(stats: ServiceStats) -> str:
    parts = [
        f"mesh_seen={stats.mesh_messages_seen}",
        f"mesh_published={stats.mesh_messages_published}",
        f"mesh_deduped={stats.mesh_messages_deduped}",
        f"chainlog_seen={stats.chainlog_events_seen}",
        f"mesh_posts={stats.chainlog_summaries_posted}",
        f"errors={len(stats.errors)}",
    ]
    if stats.errors:
        parts.append("first_error=" + stats.errors[0])
    return "Bridge pass complete: " + " ".join(parts)


if __name__ == "__main__":
    raise SystemExit(main())

