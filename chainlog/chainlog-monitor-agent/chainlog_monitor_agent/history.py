from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .models import MonitorResult


class HistoryWriter:
    def __init__(self, path: str, max_bytes: int) -> None:
        self.path = Path(path)
        self.max_bytes = max_bytes

    def append_many(self, results: Iterable[MonitorResult]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._rotate_if_needed()
        with self.path.open("a", encoding="utf-8") as handle:
            for result in results:
                handle.write(json.dumps(result.history_record(), sort_keys=True, separators=(",", ":")))
                handle.write("\n")

    def _rotate_if_needed(self) -> None:
        if not self.path.exists():
            return
        if self.path.stat().st_size < self.max_bytes:
            return
        rotated = self.path.with_name(self.path.name + ".1")
        if rotated.exists():
            rotated.unlink()
        self.path.replace(rotated)
