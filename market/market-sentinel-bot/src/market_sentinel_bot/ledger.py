from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .models import Alert


class PaperLedger:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    price REAL NOT NULL,
                    rule_type TEXT NOT NULL,
                    message TEXT NOT NULL
                )
                """
            )

    def record_alert_action(self, alert: Alert, quantity: float) -> dict[str, object] | None:
        if alert.action not in {"buy", "sell"}:
            return None
        if quantity <= 0:
            raise ValueError("paper trade quantity must be positive")
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO trades (timestamp, symbol, side, quantity, price, rule_type, message)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    alert.symbol,
                    alert.action,
                    quantity,
                    alert.price,
                    alert.rule_type,
                    alert.message,
                ),
            )
            return {
                "id": cursor.lastrowid,
                "symbol": alert.symbol,
                "side": alert.action,
                "quantity": quantity,
                "price": alert.price,
            }

    def positions(self) -> dict[str, float]:
        with self._connect() as connection:
            rows = connection.execute("SELECT symbol, side, quantity FROM trades").fetchall()
        totals: dict[str, float] = {}
        for row in rows:
            direction = 1 if row["side"] == "buy" else -1
            totals[row["symbol"]] = totals.get(row["symbol"], 0.0) + direction * float(row["quantity"])
        return totals

    def trades(self) -> list[dict[str, object]]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM trades ORDER BY id ASC").fetchall()
        return [dict(row) for row in rows]
