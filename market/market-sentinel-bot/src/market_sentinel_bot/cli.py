from __future__ import annotations

import argparse
import json
import sys

from .bot import run_loop, run_once
from .config import load_config
from .models import DISCLAIMER


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="market-sentinel",
        description="Market alert and paper-trading bot. No live trading or broker APIs.",
    )
    parser.add_argument("--config", required=True, help="Path to YAML or JSON watchlist config.")
    parser.add_argument("--mode", choices=["once", "loop"], default="once", help="Run once or continuously.")
    parser.add_argument(
        "--emit",
        action="append",
        choices=["console", "discord", "chainlog"],
        default=None,
        help="Output sink. Repeatable. Defaults to console.",
    )
    parser.add_argument("--print-summary", action="store_true", help="Print final JSON summary after the run.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    emitters = tuple(args.emit or ["console"])

    print(json.dumps({"disclaimer": DISCLAIMER}), file=sys.stderr)

    if args.mode == "once":
        result = run_once(load_config(args.config), emitters=emitters)
        if args.print_summary:
            print(json.dumps(result, sort_keys=True))
        return 0

    run_loop(lambda: load_config(args.config), emitters=emitters)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
