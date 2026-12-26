from __future__ import annotations

import platform
from datetime import datetime, timezone
from typing import Any

import psutil

from . import __version__


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def collect_disk_usage(paths: tuple[str, ...]) -> list[dict[str, Any]]:
    disks: list[dict[str, Any]] = []
    for path in paths:
        try:
            usage = psutil.disk_usage(path)
        except (FileNotFoundError, PermissionError, OSError) as exc:
            disks.append({"path": path, "error": exc.__class__.__name__})
            continue
        disks.append(
            {
                "path": path,
                "total_bytes": usage.total,
                "used_bytes": usage.used,
                "free_bytes": usage.free,
                "percent": usage.percent,
            }
        )
    return disks


def collect_metadata(paths: tuple[str, ...]) -> dict[str, Any]:
    memory = psutil.virtual_memory()
    boot_time = None
    try:
        boot_time = psutil.boot_time()
    except (OSError, RuntimeError):
        pass

    uptime_seconds = None
    if boot_time:
        uptime_seconds = max(0, int(datetime.now(timezone.utc).timestamp() - boot_time))

    return {
        "agent": {"name": "machine-fleet-agent", "version": __version__},
        "system": {
            "os": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "cpu": {
            "logical_count": psutil.cpu_count(logical=True),
            "physical_count": psutil.cpu_count(logical=False),
        },
        "memory": {
            "total_bytes": memory.total,
            "available_bytes": memory.available,
        },
        "disks": collect_disk_usage(paths),
        "uptime_seconds": uptime_seconds,
    }


def build_event(node_id: str, paths: tuple[str, ...]) -> dict[str, Any]:
    return {
        "kind": "machine.health",
        "node_id": node_id,
        "timestamp": utc_now_iso(),
        "metadata": collect_metadata(paths),
    }
