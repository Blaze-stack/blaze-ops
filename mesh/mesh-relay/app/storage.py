from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any, Optional

GENESIS_HASH = "0" * 64


@dataclass(frozen=True)
class Message:
    sequence: int
    timestamp: str
    room: str
    sender: str
    content: str
    content_hash: str
    previous_hash: str

    @property
    def message_hash(self) -> str:
        return compute_message_hash(
            sequence=self.sequence,
            timestamp=self.timestamp,
            room=self.room,
            sender=self.sender,
            content_hash=self.content_hash,
            previous_hash=self.previous_hash,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence": self.sequence,
            "timestamp": self.timestamp,
            "room": self.room,
            "sender": self.sender,
            "content": self.content,
            "content_hash": self.content_hash,
            "previous_hash": self.previous_hash,
            "message_hash": self.message_hash,
        }


def content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def compute_message_hash(
    *,
    sequence: int,
    timestamp: str,
    room: str,
    sender: str,
    content_hash: str,
    previous_hash: str,
) -> str:
    payload = {
        "sequence": sequence,
        "timestamp": timestamp,
        "room": room,
        "sender": sender,
        "content_hash": content_hash,
        "previous_hash": previous_hash,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class MessageStore:
    def __init__(self, sqlite_path: Path):
        self.sqlite_path = sqlite_path
        self._lock = RLock()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.sqlite_path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    room TEXT NOT NULL,
                    sequence INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    sender TEXT NOT NULL,
                    content TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    PRIMARY KEY (room, sequence)
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_messages_room_sequence "
                "ON messages(room, sequence)"
            )

    def append_message(self, room: str, sender: str, content: str) -> Message:
        room = normalize_room(room)
        sender = sender.strip()
        content = content.strip()
        if not sender:
            raise ValueError("sender is required")
        if not content:
            raise ValueError("content is required")

        with self._lock, self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            last = conn.execute(
                """
                SELECT sequence, timestamp, room, sender, content, content_hash, previous_hash
                FROM messages
                WHERE room = ?
                ORDER BY sequence DESC
                LIMIT 1
                """,
                (room,),
            ).fetchone()
            previous_hash = _row_to_message(last).message_hash if last else GENESIS_HASH
            sequence = int(last["sequence"]) + 1 if last else 1
            timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            msg = Message(
                sequence=sequence,
                timestamp=timestamp,
                room=room,
                sender=sender,
                content=content,
                content_hash=content_hash(content),
                previous_hash=previous_hash,
            )
            conn.execute(
                """
                INSERT INTO messages (
                    room, sequence, timestamp, sender, content, content_hash, previous_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg.room,
                    msg.sequence,
                    msg.timestamp,
                    msg.sender,
                    msg.content,
                    msg.content_hash,
                    msg.previous_hash,
                ),
            )
            conn.commit()
            return msg

    def list_messages(self, room: str, after: Optional[int] = None, limit: int = 100) -> list[Message]:
        room = normalize_room(room)
        limit = max(1, min(limit, 500))
        query = (
            "SELECT sequence, timestamp, room, sender, content, content_hash, previous_hash "
            "FROM messages WHERE room = ?"
        )
        params: list[Any] = [room]
        if after is not None:
            query += " AND sequence > ?"
            params.append(after)
        query += " ORDER BY sequence ASC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [_row_to_message(row) for row in rows]

    def verify_room(self, room: str) -> dict[str, Any]:
        messages = self.list_messages(room, limit=500)
        checked = 0
        expected_previous = GENESIS_HASH
        errors: list[dict[str, Any]] = []
        for msg in messages:
            checked += 1
            actual_content_hash = content_hash(msg.content)
            if msg.content_hash != actual_content_hash:
                errors.append(
                    {
                        "sequence": msg.sequence,
                        "field": "content_hash",
                        "expected": actual_content_hash,
                        "actual": msg.content_hash,
                    }
                )
            if msg.previous_hash != expected_previous:
                errors.append(
                    {
                        "sequence": msg.sequence,
                        "field": "previous_hash",
                        "expected": expected_previous,
                        "actual": msg.previous_hash,
                    }
                )
            expected_previous = msg.message_hash
        return {
            "room": normalize_room(room),
            "valid": len(errors) == 0,
            "checked": checked,
            "head_hash": expected_previous if checked else GENESIS_HASH,
            "errors": errors,
        }


def normalize_room(room: str) -> str:
    normalized = room.strip().lower()
    if not normalized:
        raise ValueError("room is required")
    if len(normalized) > 128:
        raise ValueError("room is too long")
    return normalized


def _row_to_message(row: sqlite3.Row) -> Message:
    return Message(
        sequence=int(row["sequence"]),
        timestamp=str(row["timestamp"]),
        room=str(row["room"]),
        sender=str(row["sender"]),
        content=str(row["content"]),
        content_hash=str(row["content_hash"]),
        previous_hash=str(row["previous_hash"]),
    )
