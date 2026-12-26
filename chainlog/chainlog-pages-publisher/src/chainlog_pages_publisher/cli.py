from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .client import ChainlogFetchError, fetch_events
from .publisher import publish_site


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="chainlog-pages")
    parser.add_argument("--chainlog-url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--title", default="Public Chainlog")
    parser.add_argument("--description", default="A static public view of recent Chainlog events.")
    args = parser.parse_args(argv)

    if args.limit < 1:
        print("error: --limit must be positive", file=sys.stderr)
        return 2

    try:
        events = fetch_events(args.chainlog_url, limit=args.limit, timeout=args.timeout)
        result = publish_site(
            events,
            args.output,
            title=args.title,
            description=args.description,
            source_url=args.chainlog_url,
        )
    except (ValueError, ChainlogFetchError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2, sort_keys=True))
    return 0
