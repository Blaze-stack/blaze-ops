from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .models import MarketRecord, utc_now_iso


class MarketStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.path)
        self._connection.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "MarketStore":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    def upsert_record(self, record: MarketRecord) -> bool:
        cursor = self._connection.execute(
            """
            INSERT OR IGNORE INTO market_records (
                source, symbol, timestamp, interval, open, high, low, close,
                price, volume, raw_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.source,
                record.symbol,
                record.timestamp,
                record.interval,
                record.open,
                record.high,
                record.low,
                record.close,
                record.price,
                record.volume,
                json.dumps(record.raw, sort_keys=True),
                utc_now_iso(),
            ),
        )
        self._connection.commit()
        return cursor.rowcount == 1

    def get_history(
        self,
        symbol: str,
        limit: int = 100,
        source: str | None = None,
        interval: str | None = None,
    ) -> list[MarketRecord]:
        clauses = ["symbol = ?"]
        params: list[Any] = [symbol.upper()]
        if source is not None:
            clauses.append("source = ?")
            params.append(source)
        if interval is not None:
            clauses.append("interval = ?")
            params.append(interval)
        params.append(int(limit))
        rows = self._connection.execute(
            f"""
            SELECT * FROM market_records
            WHERE {" AND ".join(clauses)}
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            params,
        ).fetchall()
        return [_record_from_row(row) for row in reversed(rows)]

    def export_records(self, symbol: str | None = None, limit: int | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if symbol:
            clauses.append("symbol = ?")
            params.append(symbol.upper())
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        limit_sql = ""
        if limit is not None:
            limit_sql = "LIMIT ?"
            params.append(int(limit))
        rows = self._connection.execute(
            f"""
            SELECT source, symbol, timestamp, interval, open, high, low, close,
                   price, volume, raw_json, created_at
            FROM market_records
            {where}
            ORDER BY timestamp ASC
            {limit_sql}
            """,
            params,
        ).fetchall()
        return [dict(row) for row in rows]

    def _init_schema(self) -> None:
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS market_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                symbol TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                interval TEXT NOT NULL,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                price REAL,
                volume REAL,
                raw_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(source, symbol, timestamp, interval)
            )
            """
        )
        self._connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_market_records_symbol_time
            ON market_records(symbol, timestamp)
            """
        )
        self._connection.commit()


def _record_from_row(row: sqlite3.Row) -> MarketRecord:
    return MarketRecord(
        source=row["source"],
        symbol=row["symbol"],
        timestamp=row["timestamp"],
        interval=row["interval"],
        open=row["open"],
        high=row["high"],
        low=row["low"],
        close=row["close"],
        price=row["price"],
        volume=row["volume"],
        raw=json.loads(row["raw_json"] or "{}"),
    )
