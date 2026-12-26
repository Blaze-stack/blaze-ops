from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_first(*names: str) -> str | None:
    for name in names:
        value = os.getenv(name)
        if value:
            return value
    return None


def default_disk_paths() -> list[str]:
    if sys.platform.startswith("win"):
        system_drive = os.getenv("SystemDrive", "C:")
        return [f"{system_drive}\\"]
    return ["/"]


def parse_path_env(value: str | None) -> list[str]:
    if not value:
        return []
    separator = ";" if sys.platform.startswith("win") else ":"
    return [part.strip() for part in value.split(separator) if part.strip()]


@dataclass(frozen=True)
class AgentConfig:
    chainlog_url: str | None
    node_id: str
    interval: float
    loop: bool
    paths: tuple[str, ...]
    output_json: Path | None
    timeout: float


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="machine-fleet-agent",
        description="Privacy-preserving machine health logger for Chainlog/Public Ops Status endpoints.",
    )
    parser.add_argument("--chainlog-url", default=None, help="Base endpoint URL. Posts to <url>/events when set.")
    parser.add_argument("--node-id", default=None, help="Public node id to include in events. Defaults to anonymous.")
    parser.add_argument("--interval", type=float, default=None, help="Loop interval in seconds.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="Collect once, publish/write, and exit.")
    mode.add_argument("--loop", action="store_true", help="Collect and publish/write until interrupted.")
    parser.add_argument("--path", action="append", dest="paths", help="Disk path to measure. Repeatable.")
    parser.add_argument("--output-json", default=None, help="Optional local JSON output file.")
    parser.add_argument("--timeout", type=float, default=None, help="HTTP POST timeout in seconds.")
    return parser


def config_from_args(argv: Iterable[str] | None = None) -> AgentConfig:
    args = build_parser().parse_args(argv)

    interval = args.interval
    if interval is None:
        interval = float(_env_first("MACHINE_FLEET_INTERVAL", "INTERVAL_SECONDS") or "60")
    if interval <= 0:
        raise ValueError("interval must be greater than zero")

    timeout = args.timeout
    if timeout is None:
        timeout = float(os.getenv("MACHINE_FLEET_TIMEOUT", "10"))
    if timeout <= 0:
        raise ValueError("timeout must be greater than zero")

    env_loop = _env_bool("MACHINE_FLEET_LOOP", False)
    env_once = _env_bool("MACHINE_FLEET_ONCE", False)
    loop = bool(args.loop or (env_loop and not args.once and not env_once))

    paths = args.paths or parse_path_env(os.getenv("MACHINE_FLEET_PATHS")) or default_disk_paths()
    output_json = args.output_json or _env_first("MACHINE_FLEET_OUTPUT_JSON", "OUTPUT_JSON")

    return AgentConfig(
        chainlog_url=args.chainlog_url or os.getenv("CHAINLOG_URL") or None,
        node_id=args.node_id or os.getenv("NODE_ID") or "anonymous",
        interval=interval,
        loop=loop,
        paths=tuple(paths),
        output_json=Path(output_json) if output_json else None,
        timeout=timeout,
    )
