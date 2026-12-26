"""Command line interface for local task testing."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .errors import TaskPackError
from .runner import available_tasks, get_schema, run_task


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run safe EdgePower task-pack handlers.")
    parser.add_argument("input", nargs="?", help="JSON file containing {'task': ..., 'payload': ...}.")
    parser.add_argument("--list", action="store_true", help="List available task names.")
    parser.add_argument("--schema", help="Print the schema for a task.")
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps({"tasks": available_tasks()}, indent=2, sort_keys=True))
        return 0

    if args.schema:
        try:
            print(json.dumps(get_schema(args.schema), indent=2, sort_keys=True))
            return 0
        except TaskPackError as exc:
            print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
            return 2

    if not args.input:
        parser.error("input is required unless --list or --schema is used")

    try:
        envelope = json.loads(Path(args.input).read_text(encoding="utf-8"))
        task = envelope["task"]
        payload = envelope.get("payload", {})
        if not isinstance(payload, dict):
            raise ValueError("payload must be an object")
        print(json.dumps(run_task(task, payload), indent=2, sort_keys=True))
        return 0
    except (OSError, KeyError, ValueError, json.JSONDecodeError, TaskPackError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
