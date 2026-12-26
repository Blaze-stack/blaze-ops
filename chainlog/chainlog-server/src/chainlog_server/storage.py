from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from .models import EventRecord, VerifyResponse


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def canonical_json(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def canonical_event_content(
    *,
    sequence: int,
    timestamp: str,
    kind: str,
    message: str,
    actor: Optional[str],
    metadata: dict[str, Any],
    previous_hash: Optional[str],
) -> dict[str, Any]:
    return {
        "actor": actor,
        "kind": kind,
        "message": message,
        "metadata": metadata,
        "previous_hash": previous_hash,
        "sequence": sequence,
        "timestamp": timestamp,
    }


def compute_event_hash(
    *,
    sequence: int,
    timestamp: str,
    kind: str,
    message: str,
    actor: Optional[str],
    metadata: dict[str, Any],
    previous_hash: Optional[str],
) -> str:
    payload = canonical_event_content(
        sequence=sequence,
        timestamp=timestamp,
        kind=kind,
        message=message,
        actor=actor,
        metadata=metadata,
        previous_hash=previous_hash,
    )
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


class SQLiteChainlogStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    sequence INTEGER PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    message TEXT NOT NULL,
                    actor TEXT,
                    metadata TEXT NOT NULL,
                    previous_hash TEXT,
                    hash TEXT NOT NULL UNIQUE
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp DESC)"
            )

    def append_event(
        self,
        *,
        kind: str,
        message: str,
        actor: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> EventRecord:
        metadata = metadata or {}
        metadata_json = canonical_json(metadata)

        with self._connect() as conn:
            transaction_started = False
            try:
                conn.execute("BEGIN IMMEDIATE")
                transaction_started = True
                previous = conn.execute(
                    "SELECT sequence, hash FROM events ORDER BY sequence DESC LIMIT 1"
                ).fetchone()

                sequence = int(previous["sequence"]) + 1 if previous else 1
                previous_hash = str(previous["hash"]) if previous else None
                timestamp = utc_timestamp()
                event_hash = compute_event_hash(
                    sequence=sequence,
                    timestamp=timestamp,
                    kind=kind,
                    message=message,
                    actor=actor,
                    metadata=metadata,
                    previous_hash=previous_hash,
                )

                conn.execute(
                    """
                    INSERT INTO events (
                        sequence,
                        timestamp,
                        kind,
                        message,
                        actor,
                        metadata,
                        previous_hash,
                        hash
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sequence,
                        timestamp,
                        kind,
                        message,
                        actor,
                        metadata_json,
                        previous_hash,
                        event_hash,
                    ),
                )
                conn.execute("COMMIT")
            except Exception:
                if transaction_started:
                    conn.execute("ROLLBACK")
                raise

        return EventRecord(
            sequence=sequence,
            timestamp=timestamp,
            kind=kind,
            message=message,
            actor=actor,
            metadata=metadata,
            previous_hash=previous_hash,
            hash=event_hash,
        )

    def list_events(self, *, limit: int = 100) -> list[EventRecord]:
        limit = max(1, min(limit, 1000))
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT sequence, timestamp, kind, message, actor, metadata, previous_hash, hash
                FROM events
                ORDER BY sequence DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def verify_chain(self) -> VerifyResponse:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT sequence, timestamp, kind, message, actor, metadata, previous_hash, hash
                FROM events
                ORDER BY sequence ASC
                """
            ).fetchall()

        expected_sequence = 1
        expected_previous_hash: Optional[str] = None
        head_hash: Optional[str] = None

        for row in rows:
            sequence = int(row["sequence"])
            if sequence != expected_sequence:
                return VerifyResponse(
                    ok=False,
                    event_count=len(rows),
                    broken_sequence=expected_sequence,
                    reason=f"expected sequence {expected_sequence}, found {sequence}",
                    head_hash=head_hash,
                )

            previous_hash = row["previous_hash"]
            if previous_hash != expected_previous_hash:
                return VerifyResponse(
                    ok=False,
                    event_count=len(rows),
                    broken_sequence=sequence,
                    reason="previous_hash does not match prior event hash",
                    head_hash=head_hash,
                )

            try:
                metadata = self._decode_metadata(row["metadata"], sequence)
            except ValueError as exc:
                return VerifyResponse(
                    ok=False,
                    event_count=len(rows),
                    broken_sequence=sequence,
                    reason=str(exc),
                    head_hash=head_hash,
                )
            expected_hash = compute_event_hash(
                sequence=sequence,
                timestamp=row["timestamp"],
                kind=row["kind"],
                message=row["message"],
                actor=row["actor"],
                metadata=metadata,
                previous_hash=previous_hash,
            )
            stored_hash = row["hash"]
            if stored_hash != expected_hash:
                return VerifyResponse(
                    ok=False,
                    event_count=len(rows),
                    broken_sequence=sequence,
                    reason="stored hash does not match canonical event content",
                    head_hash=head_hash,
                )

            expected_previous_hash = stored_hash
            head_hash = stored_hash
            expected_sequence += 1

        return VerifyResponse(
            ok=True,
            event_count=len(rows),
            broken_sequence=None,
            reason=None,
            head_hash=head_hash,
        )

    def _row_to_record(self, row: sqlite3.Row) -> EventRecord:
        sequence = int(row["sequence"])
        return EventRecord(
            sequence=sequence,
            timestamp=row["timestamp"],
            kind=row["kind"],
            message=row["message"],
            actor=row["actor"],
            metadata=self._decode_metadata(row["metadata"], sequence),
            previous_hash=row["previous_hash"],
            hash=row["hash"],
        )

    @staticmethod
    def _decode_metadata(raw_metadata: str, sequence: int) -> dict[str, Any]:
        try:
            decoded = json.loads(raw_metadata)
        except json.JSONDecodeError as exc:
            raise ValueError(f"event {sequence} has invalid metadata JSON") from exc
        if not isinstance(decoded, dict):
            raise ValueError(f"event {sequence} metadata must be a JSON object")
        return decoded
