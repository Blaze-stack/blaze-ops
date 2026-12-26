from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterable, Mapping


class DedupeStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def has_seen(self, keys: Iterable[str]) -> bool:
        keys = tuple(keys)
        if not keys:
            return False
        placeholders = ",".join("?" for _ in keys)
        with self._connect() as conn:
            row = conn.execute(f"SELECT 1 FROM seen WHERE key IN ({placeholders}) LIMIT 1", keys).fetchone()
            return row is not None

    def mark_seen(self, keys: Iterable[str], *, metadata: Mapping[str, Any] | None = None) -> None:
        now = _utc_now()
        payload = json.dumps(dict(metadata or {}), ensure_ascii=False, sort_keys=True)
        with self._connect() as conn:
            conn.executemany(
                "INSERT OR IGNORE INTO seen(key, first_seen_at, metadata_json) VALUES (?, ?, ?)",
                [(key, now, payload) for key in keys],
            )

    def record_event(
        self,
        event: Mapping[str, Any],
        *,
        direction: str,
        room_id: str | None,
        dedupe_keys: Iterable[str],
    ) -> None:
        event_id = str(event.get("id") or "")
        event_type = str(event.get("type") or "")
        summary = str(event.get("summary") or "")
        payload = json.dumps(event, ensure_ascii=False, sort_keys=True)
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO history(
                    event_id, direction, room_id, event_type, summary,
                    dedupe_keys_json, event_json, recorded_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    direction,
                    room_id,
                    event_type,
                    summary,
                    json.dumps(list(dedupe_keys), ensure_ascii=False),
                    payload,
                    now,
                ),
            )

    def get_cursor(self, name: str) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM cursors WHERE name = ?", (name,)).fetchone()
            return str(row[0]) if row else None

    def set_cursor(self, name: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO cursors(name, value, updated_at) VALUES (?, ?, ?)",
                (name, value, _utc_now()),
            )

    def iter_events(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT event_json FROM history ORDER BY recorded_at, event_id").fetchall()
        return [json.loads(row[0]) for row in rows]

    def export_jsonl(self, output_path: str | Path | None = None) -> str:
        lines = [json.dumps(event, ensure_ascii=False, sort_keys=True) for event in self.iter_events()]
        text = "\n".join(lines)
        if text:
            text += "\n"
        if output_path is not None:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return text

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS seen(
                    key TEXT PRIMARY KEY,
                    first_seen_at TEXT NOT NULL,
                    metadata_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS history(
                    event_id TEXT PRIMARY KEY,
                    direction TEXT NOT NULL,
                    room_id TEXT,
                    event_type TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    dedupe_keys_json TEXT NOT NULL,
                    event_json TEXT NOT NULL,
                    recorded_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cursors(
                    name TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()

