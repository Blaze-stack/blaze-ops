from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

from .config import ConfigError, load_config
from .runner import RunSummary, run_once
from .store import MarketStore


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        if args.command == "once":
            summary = run_once(config, publish=not args.no_publish)
            print(_summary_line(summary))
            return 0
        if args.command == "loop":
            interval = args.interval or config.poll_interval_seconds
            iterations = args.iterations
            count = 0
            while iterations is None or count < iterations:
                count += 1
                summary = run_once(config, publish=not args.no_publish)
                print(_summary_line(summary, prefix=f"iteration={count}"))
                if iterations is not None and count >= iterations:
                    break
                time.sleep(interval)
            return 0
        if args.command == "export":
            rows = _load_export_rows(config.database_path, symbol=args.symbol, limit=args.limit)
            _write_export(rows, export_format=args.format, output=args.output)
            return 0
    except (ConfigError, OSError, RuntimeError, ValueError) as exc:
        print(f"market-data-chain error: {exc}", file=sys.stderr)
        return 1
    parser.print_help()
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="market-data-chain",
        description="Record market snapshots/candles and publish public-safe Chainlog/Discord events.",
    )
    parser.add_argument("--config", default="config.json", help="Path to JSON config file.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    once = subparsers.add_parser("once", help="Fetch configured feeds once, store records, and publish events.")
    once.add_argument("--no-publish", action="store_true", help="Store records without publishing outputs.")

    loop = subparsers.add_parser("loop", help="Run continuously as a polling service.")
    loop.add_argument("--interval", type=int, help="Polling interval in seconds. Defaults to config poll_interval_seconds.")
    loop.add_argument("--iterations", type=int, help="Optional maximum iterations for supervised runs.")
    loop.add_argument("--no-publish", action="store_true", help="Store records without publishing outputs.")

    export = subparsers.add_parser("export", help="Export stored SQLite history.")
    export.add_argument("--format", choices=["json", "csv"], default="json", help="Export format.")
    export.add_argument("--symbol", help="Optional symbol filter.")
    export.add_argument("--limit", type=int, help="Optional maximum rows.")
    export.add_argument("--output", help="Optional output file path. Defaults to stdout.")
    return parser


def _summary_line(summary: RunSummary, prefix: str | None = None) -> str:
    parts = []
    if prefix:
        parts.append(prefix)
    parts.extend(
        [
            f"fetched={summary.fetched}",
            f"stored={summary.stored}",
            f"snapshots={summary.snapshots}",
            f"alerts={summary.alerts}",
        ]
    )
    output_counts = summary.output_status_counts()
    if output_counts:
        rendered = ",".join(f"{key}={value}" for key, value in sorted(output_counts.items()))
        parts.append(f"outputs={rendered}")
    return " ".join(parts)


def _load_export_rows(database_path: Path, symbol: str | None = None, limit: int | None = None) -> list[dict[str, Any]]:
    with MarketStore(database_path) as store:
        return store.export_records(symbol=symbol, limit=limit)


def _write_export(rows: list[dict[str, Any]], export_format: str, output: str | None = None) -> None:
    if export_format == "json":
        rendered = json.dumps(rows, indent=2, sort_keys=True)
        _write_text(rendered + "\n", output)
        return
    if export_format == "csv":
        if not rows:
            _write_text("", output)
            return
        from io import StringIO

        buffer = StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        _write_text(buffer.getvalue(), output)
        return
    raise ValueError(f"Unsupported export format: {export_format}")


def _write_text(text: str, output: str | None = None) -> None:
    if output:
        Path(output).write_text(text, encoding="utf-8")
    else:
        print(text, end="")
