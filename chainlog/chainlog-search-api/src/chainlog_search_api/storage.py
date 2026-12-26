from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Iterable, Optional, Union

from .models import Event


class EventStore:
    def __init__(self, path: Union[Path, str]):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fts_enabled: Optional[bool] = None
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @property
    def fts_enabled(self) -> bool:
        if self._fts_enabled is None:
            with self.connect() as conn:
                self._fts_enabled = self._detect_fts(conn)
        return self._fts_enabled

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    hash TEXT PRIMARY KEY,
                    sequence INTEGER,
                    timestamp TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    message TEXT NOT NULL,
                    actor TEXT,
                    metadata TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_events_sequence ON events(sequence)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_events_kind ON events(kind)")
            self._fts_enabled = self._detect_fts(conn)
            if self._fts_enabled:
                conn.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS events_fts USING fts5(
                        hash UNINDEXED,
                        kind,
                        message,
                        actor,
                        metadata
                    )
                    """
                )

    def _detect_fts(self, conn: sqlite3.Connection) -> bool:
        try:
            conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS _fts_probe USING fts5(value)")
            conn.execute("DROP TABLE IF EXISTS _fts_probe")
            return True
        except sqlite3.OperationalError:
            return False

    def upsert_events(self, events: Iterable[Event]) -> tuple[int, int]:
        inserted = 0
        updated = 0
        with self.connect() as conn:
            fts_enabled = self._detect_fts(conn)
            self._fts_enabled = fts_enabled
            for event in events:
                existed = conn.execute(
                    "SELECT 1 FROM events WHERE hash = ?",
                    (event.hash,),
                ).fetchone()
                conn.execute(
                    """
                    INSERT INTO events(hash, sequence, timestamp, kind, message, actor, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(hash) DO UPDATE SET
                        sequence = excluded.sequence,
                        timestamp = excluded.timestamp,
                        kind = excluded.kind,
                        message = excluded.message,
                        actor = excluded.actor,
                        metadata = excluded.metadata
                    """,
                    (
                        event.hash,
                        event.sequence,
                        event.timestamp.isoformat(),
                        event.kind,
                        event.message,
                        event.actor,
                        json.dumps(event.metadata, sort_keys=True),
                    ),
                )
                if fts_enabled:
                    conn.execute("DELETE FROM events_fts WHERE hash = ?", (event.hash,))
                    conn.execute(
                        """
                        INSERT INTO events_fts(hash, kind, message, actor, metadata)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            event.hash,
                            event.kind,
                            event.message,
                            event.actor or "",
                            json.dumps(event.metadata, sort_keys=True),
                        ),
                    )
                if existed:
                    updated += 1
                else:
                    inserted += 1
        return inserted, updated

    def list_events(self, limit: int = 100, offset: int = 0, kind: Optional[str] = None) -> list[Event]:
        clauses: list[str] = []
        params: list[object] = []
        if kind:
            clauses.append("kind = ?")
            params.append(kind)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.extend([limit, offset])
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM events
                {where}
                ORDER BY COALESCE(sequence, 9223372036854775807), timestamp, hash
                LIMIT ? OFFSET ?
                """,
                params,
            ).fetchall()
        return [self._row_to_event(row) for row in rows]

    def search(self, query: str, limit: int = 100, offset: int = 0) -> list[Event]:
        cleaned = query.strip()
        if not cleaned:
            return self.list_events(limit=limit, offset=offset)
        with self.connect() as conn:
            if self._detect_fts(conn):
                self._fts_enabled = True
                fts_query = self._fts_query(cleaned)
                rows = conn.execute(
                    """
                    SELECT e.*
                    FROM events_fts f
                    JOIN events e ON e.hash = f.hash
                    WHERE events_fts MATCH ?
                    ORDER BY rank, COALESCE(e.sequence, 9223372036854775807), e.timestamp
                    LIMIT ? OFFSET ?
                    """,
                    (fts_query, limit, offset),
                ).fetchall()
            else:
                self._fts_enabled = False
                like = f"%{cleaned.lower()}%"
                rows = conn.execute(
                    """
                    SELECT * FROM events
                    WHERE lower(kind) LIKE ?
                       OR lower(message) LIKE ?
                       OR lower(COALESCE(actor, '')) LIKE ?
                       OR lower(metadata) LIKE ?
                    ORDER BY COALESCE(sequence, 9223372036854775807), timestamp, hash
                    LIMIT ? OFFSET ?
                    """,
                    (like, like, like, like, limit, offset),
                ).fetchall()
        return [self._row_to_event(row) for row in rows]

    def timeline(self, limit: int = 100) -> list[dict[str, object]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT substr(timestamp, 1, 10) AS day, kind, COUNT(*) AS count
                FROM events
                GROUP BY day, kind
                ORDER BY day DESC, kind
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def iter_events(self) -> Iterable[Event]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM events
                ORDER BY COALESCE(sequence, 9223372036854775807), timestamp, hash
                """
            ).fetchall()
        for row in rows:
            yield self._row_to_event(row)

    def latest_sequence(self) -> Optional[int]:
        with self.connect() as conn:
            row = conn.execute("SELECT MAX(sequence) AS latest FROM events").fetchone()
        return row["latest"] if row and row["latest"] is not None else None

    def count(self) -> int:
        with self.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS count FROM events").fetchone()
        return int(row["count"])

    def _row_to_event(self, row: sqlite3.Row) -> Event:
        return Event(
            hash=row["hash"],
            sequence=row["sequence"],
            timestamp=row["timestamp"],
            kind=row["kind"],
            message=row["message"],
            actor=row["actor"],
            metadata=json.loads(row["metadata"]),
        )

    def _fts_query(self, query: str) -> str:
        tokens = [token.replace('"', "") for token in query.split() if token.strip()]
        return " ".join(f'"{token}"' for token in tokens) or '""'
