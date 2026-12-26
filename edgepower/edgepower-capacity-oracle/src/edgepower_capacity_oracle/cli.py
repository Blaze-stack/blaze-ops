from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

from . import __version__
from .config import ConfigError, OutputConfig, load_config
from .events import build_capacity_event
from .normalizer import normalize_results
from .outputs import OutputError, publish_outputs
from .scorer import assess_offers
from .sources import SourceError, fetch_all
from .store import SQLiteStore, StoreError


class OracleRuntimeError(RuntimeError):
    """Raised for safe, user-facing runtime failures."""


def run_once(
    config_path: str,
    db_path: str | None = None,
    json_output: str | None = None,
    dry_run: bool = False,
    print_event: bool = False,
) -> dict[str, Any]:
    config = load_config(config_path)
    if db_path:
        config.store_path = str(Path(db_path).expanduser().resolve())
    outputs = list(config.outputs)
    if json_output:
        outputs.append(OutputConfig(type="json", enabled=True, path=str(Path(json_output).expanduser().resolve()), pretty=True))

    results = fetch_all(config.sources)
    offers = normalize_results(results)
    assessments = assess_offers(offers, config.scoring)
    event = build_capacity_event(
        assessments,
        node_id_mode=config.public_event.node_id_mode,
        node_id_salt=config.public_event.node_id_salt,
        top_n=config.public_event.top_n,
    )
    store = SQLiteStore(config.store_path)
    store.save_snapshot(assessments, event)
    publish_results = publish_outputs(outputs, event, dry_run=dry_run)

    if print_event:
        print(json.dumps(event, indent=2, sort_keys=True))
    _print_run_summary(event, publish_results)
    return event


def export_events(db_path: str, limit: int, latest: bool, pretty: bool) -> list[dict[str, Any]]:
    store = SQLiteStore(str(Path(db_path).expanduser().resolve()))
    if latest:
        event = store.latest_event()
        events = [event] if event else []
    else:
        events = store.export_events(limit)
    print(json.dumps(events[0] if latest and events else events, indent=2 if pretty else None, sort_keys=pretty))
    return events


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edgepower-capacity-oracle",
        description="Score EdgePower capacity offers and publish public edgepower.capacity events.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subcommands = parser.add_subparsers(dest="command", required=True)

    once = subcommands.add_parser("once", help="fetch sources, score capacity, persist a snapshot, and publish outputs")
    once.add_argument("--config", required=True, help="path to config JSON")
    once.add_argument("--db", help="override SQLite store path")
    once.add_argument("--json-output", help="write the public event JSON to this path")
    once.add_argument("--dry-run", action="store_true", help="skip Chainlog and Discord network publishes")
    once.add_argument("--print-event", action="store_true", help="print the public event payload")

    loop = subcommands.add_parser("loop", help="run continuously as a small service")
    loop.add_argument("--config", required=True, help="path to config JSON")
    loop.add_argument("--db", help="override SQLite store path")
    loop.add_argument("--interval", type=int, help="poll interval in seconds")
    loop.add_argument("--iterations", type=int, help="stop after this many iterations, useful for supervisors/tests")
    loop.add_argument("--dry-run", action="store_true", help="skip Chainlog and Discord network publishes")

    export = subcommands.add_parser("export", help="export persisted public events from SQLite")
    export.add_argument("--db", required=True, help="SQLite store path")
    export.add_argument("--limit", type=int, default=10, help="number of events to export")
    export.add_argument("--latest", action="store_true", help="export only the latest event")
    export.add_argument("--pretty", action="store_true", help="pretty-print JSON")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "once":
            run_once(args.config, db_path=args.db, json_output=args.json_output, dry_run=args.dry_run, print_event=args.print_event)
            return 0
        if args.command == "loop":
            return _run_loop(args)
        if args.command == "export":
            export_events(args.db, args.limit, args.latest, args.pretty)
            return 0
    except (ConfigError, SourceError, OutputError, StoreError, OracleRuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 1


def _run_loop(args: argparse.Namespace) -> int:
    iterations = 0
    while True:
        event = run_once(args.config, db_path=args.db, dry_run=args.dry_run, print_event=False)
        iterations += 1
        if args.iterations is not None and iterations >= args.iterations:
            return 0
        interval = args.interval
        if interval is None:
            interval = int(load_config(args.config).poll_interval_seconds)
        print(f"sleeping {interval}s after snapshot {event['snapshot_id']}", flush=True)
        time.sleep(max(interval, 1))


def _print_run_summary(event: dict[str, Any], publish_results: list[Any]) -> None:
    summary = event.get("summary", {})
    print(
        "stored snapshot "
        f"{event.get('snapshot_id')} with {summary.get('total_nodes', 0)} nodes; "
        f"{summary.get('healthy_nodes', 0)} healthy, "
        f"{summary.get('stale_nodes', 0)} stale, "
        f"{summary.get('overloaded_nodes', 0)} overloaded"
    )
    for result in publish_results:
        target = f" to {result.target}" if result.target else ""
        print(f"output {result.type}: {result.status}{target}")


if __name__ == "__main__":
    raise SystemExit(main())
