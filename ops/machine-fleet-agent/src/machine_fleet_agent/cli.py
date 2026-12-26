from __future__ import annotations

import json
import sys
import time
from typing import Iterable

from .config import config_from_args
from .publisher import post_event, write_json
from .telemetry import build_event


def run_once(argv: Iterable[str] | None = None) -> int:
    config = config_from_args(argv)
    event = build_event(config.node_id, config.paths)

    if config.output_json:
        write_json(config.output_json, event)

    if config.chainlog_url:
        result = post_event(config.chainlog_url, event, timeout=config.timeout)
        if not result["ok"]:
            print(
                json.dumps({"published": False, "status": result["status"], "body": result["body"]}),
                file=sys.stderr,
            )
            return 2

    print(json.dumps(event, indent=2, sort_keys=True))
    return 0


def main(argv: Iterable[str] | None = None) -> int:
    try:
        config = config_from_args(argv)
    except ValueError as exc:
        print(f"machine-fleet-agent: {exc}", file=sys.stderr)
        return 2

    while True:
        event = build_event(config.node_id, config.paths)

        if config.output_json:
            write_json(config.output_json, event)

        if config.chainlog_url:
            result = post_event(config.chainlog_url, event, timeout=config.timeout)
            if not result["ok"]:
                print(
                    json.dumps({"published": False, "status": result["status"], "body": result["body"]}),
                    file=sys.stderr,
                )
                if not config.loop:
                    return 2

        print(json.dumps(event, indent=2, sort_keys=True), flush=True)

        if not config.loop:
            return 0

        time.sleep(config.interval)
