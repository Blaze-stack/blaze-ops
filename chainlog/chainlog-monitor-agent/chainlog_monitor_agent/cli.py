from __future__ import annotations

import argparse
import sys
from typing import Optional, Sequence

from .config import ConfigError, load_config, summarize_config
from .models import Settings
from .service import MonitorService, summarize_results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run Chainlog/Public Ops uptime and synthetic monitor checks.")
    parser.add_argument("--config", default="config.json", help="Path to JSON config file.")
    parser.add_argument("--mode", choices=["once", "loop"], default="once", help="Run one pass or continuously.")
    parser.add_argument("--dry-run", action="store_true", help="Do not send Chainlog/Discord outputs; print all events as JSON.")
    parser.add_argument("--validate-config", action="store_true", help="Validate config and exit without probing.")
    parser.add_argument("--history-file", help="Override the configured JSONL history file.")
    parser.add_argument("--interval-seconds", type=float, help="Override loop interval seconds.")
    parser.add_argument("--fail-on-problem", action="store_true", help="In once mode, return 1 when any monitor is degraded/down.")
    parser.add_argument("--quiet", action="store_true", help="Suppress summary lines on stderr.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print("config error: %s" % exc, file=sys.stderr)
        return 2

    if args.history_file or args.interval_seconds:
        config = _with_overrides(config, history_file=args.history_file, interval_seconds=args.interval_seconds)

    if args.validate_config:
        if not args.quiet:
            print("config ok: %s" % summarize_config(config), file=sys.stderr)
        return 0

    service = MonitorService(config, dry_run=args.dry_run)
    try:
        if args.mode == "once":
            results = service.run_once()
            if not args.quiet:
                print("monitor pass: %s" % summarize_results(results), file=sys.stderr)
            if args.fail_on_problem and any(not result.ok for result in results):
                return 1
            return 0
        service.run_loop()
    except KeyboardInterrupt:
        if not args.quiet:
            print("stopped", file=sys.stderr)
        return 130
    return 0


def _with_overrides(config, history_file: Optional[str], interval_seconds: Optional[float]):
    settings = Settings(
        interval_seconds=interval_seconds if interval_seconds is not None else config.settings.interval_seconds,
        timeout_seconds=config.settings.timeout_seconds,
        history_file=history_file if history_file is not None else config.settings.history_file,
        history_max_bytes=config.settings.history_max_bytes,
        user_agent=config.settings.user_agent,
    )
    return type(config)(settings=settings, monitors=config.monitors, outputs=config.outputs)


if __name__ == "__main__":
    raise SystemExit(main())
