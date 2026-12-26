from __future__ import annotations

import sys
import time
from typing import List, Optional

from .history import HistoryWriter
from .models import AppConfig, MonitorResult
from .outputs import Output, build_outputs, dry_run_outputs, send_outputs
from .probes import run_probe


class MonitorService:
    def __init__(self, config: AppConfig, outputs: Optional[List[Output]] = None, dry_run: bool = False) -> None:
        self.config = config
        self.outputs = outputs if outputs is not None else (dry_run_outputs() if dry_run else build_outputs(config.outputs))
        self.history = HistoryWriter(config.settings.history_file, config.settings.history_max_bytes)

    def run_once(self) -> List[MonitorResult]:
        results = [run_probe(monitor) for monitor in self.config.monitors]
        self.history.append_many(results)
        errors = send_outputs(self.outputs, results)
        for error in errors:
            print("output error: %s" % error, file=sys.stderr)
        return results

    def run_loop(self) -> None:
        interval = max(1.0, self.config.settings.interval_seconds)
        while True:
            self.run_once()
            time.sleep(interval)


def summarize_results(results: List[MonitorResult]) -> str:
    up = sum(1 for result in results if result.status == "up")
    degraded = sum(1 for result in results if result.status == "degraded")
    down = sum(1 for result in results if result.status == "down")
    return "up=%s degraded=%s down=%s" % (up, degraded, down)
