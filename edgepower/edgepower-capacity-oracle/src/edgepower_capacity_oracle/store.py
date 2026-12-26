from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .models import NodeAssessment, isoformat_z, utc_now


class StoreError(RuntimeError):
    """Raised when snapshot persistence fails."""


class SQLiteStore:
    def __init__(self, path: str) -> None:
        self.path = Path(path)

    def initialize(self) -> None:
        if self.path.parent:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS snapshots (
                    snapshot_id TEXT PRIMARY KEY,
                    observed_at TEXT NOT NULL,
                    total_offers INTEGER NOT NULL,
                    summary_json TEXT NOT NULL,
                    event_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS offers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    snapshot_id TEXT NOT NULL,
                    rank INTEGER NOT NULL,
                    node_id TEXT NOT NULL,
                    source TEXT NOT NULL,
                    score REAL NOT NULL,
                    status TEXT NOT NULL,
                    stale INTEGER NOT NULL,
                    overloaded INTEGER NOT NULL,
                    unavailable INTEGER NOT NULL,
                    offer_json TEXT NOT NULL,
                    assessment_json TEXT NOT NULL,
                    FOREIGN KEY(snapshot_id) REFERENCES snapshots(snapshot_id)
                );

                CREATE INDEX IF NOT EXISTS idx_offers_snapshot_rank
                    ON offers(snapshot_id, rank);
                CREATE INDEX IF NOT EXISTS idx_snapshots_observed_at
                    ON snapshots(observed_at);
                """
            )

    def save_snapshot(self, assessments: list[NodeAssessment], event: dict[str, Any]) -> str:
        self.initialize()
        snapshot_id = str(event["snapshot_id"])
        observed_at = str(event["observed_at"])
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO snapshots
                    (snapshot_id, observed_at, total_offers, summary_json, event_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot_id,
                    observed_at,
                    len(assessments),
                    json.dumps(event.get("summary", {}), sort_keys=True),
                    json.dumps(event, sort_keys=True),
                    isoformat_z(utc_now()),
                ),
            )
            conn.execute("DELETE FROM offers WHERE snapshot_id = ?", (snapshot_id,))
            for assessment in assessments:
                offer = assessment.offer
                conn.execute(
                    """
                    INSERT INTO offers
                        (snapshot_id, rank, node_id, source, score, status, stale, overloaded,
                         unavailable, offer_json, assessment_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        snapshot_id,
                        assessment.rank,
                        offer.stable_id(),
                        offer.source,
                        assessment.score,
                        offer.status,
                        int(assessment.stale),
                        int(assessment.overloaded),
                        int(assessment.unavailable),
                        json.dumps(offer.to_dict(), sort_keys=True),
                        json.dumps(assessment.to_dict(), sort_keys=True),
                    ),
                )
        return snapshot_id

    def latest_event(self) -> dict[str, Any] | None:
        self.initialize()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT event_json FROM snapshots ORDER BY observed_at DESC, created_at DESC LIMIT 1"
            ).fetchone()
        if row is None:
            return None
        return json.loads(row["event_json"])

    def export_events(self, limit: int = 10) -> list[dict[str, Any]]:
        self.initialize()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT event_json FROM snapshots ORDER BY observed_at DESC, created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [json.loads(row["event_json"]) for row in rows]

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.path))
        conn.row_factory = sqlite3.Row
        return conn
