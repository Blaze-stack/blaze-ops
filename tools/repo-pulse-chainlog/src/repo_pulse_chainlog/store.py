"""Local SQLite and JSONL history store."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from .metrics import RepoMetrics


class HistoryStore:
    def __init__(self, *, sqlite_path: Path, json_path: Path | None = None) -> None:
        self.sqlite_path = sqlite_path
        self.json_path = json_path

    def initialize(self) -> None:
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.sqlite_path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS repo_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    repo_full_name TEXT NOT NULL,
                    risk TEXT NOT NULL,
                    open_issues INTEGER NOT NULL,
                    open_pull_requests INTEGER NOT NULL,
                    recent_commits INTEGER NOT NULL,
                    stale_branch_count INTEGER NOT NULL,
                    workflow_conclusion TEXT,
                    payload_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    repo_full_name TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            connection.commit()
        if self.json_path:
            self.json_path.parent.mkdir(parents=True, exist_ok=True)

    def save_run(self, *, run_id: str, metrics: Iterable[RepoMetrics], events: Iterable[dict[str, Any]]) -> None:
        metric_list = list(metrics)
        event_list = list(events)
        self.initialize()
        with sqlite3.connect(self.sqlite_path) as connection:
            for item in metric_list:
                payload = item.to_dict()
                connection.execute(
                    """
                    INSERT INTO repo_metrics (
                        run_id,
                        observed_at,
                        repo_full_name,
                        risk,
                        open_issues,
                        open_pull_requests,
                        recent_commits,
                        stale_branch_count,
                        workflow_conclusion,
                        payload_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        item.observed_at,
                        item.full_name,
                        item.risk,
                        item.open_issues,
                        item.open_pull_requests,
                        item.recent_commits,
                        len(item.stale_branches),
                        item.workflow.conclusion,
                        json.dumps(payload, sort_keys=True),
                    ),
                )
            for event in event_list:
                connection.execute(
                    """
                    INSERT INTO events (
                        run_id,
                        observed_at,
                        event_type,
                        repo_full_name,
                        payload_json
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        str(event.get("observed_at", "")),
                        str(event.get("type", "")),
                        str(event.get("repo", {}).get("full_name", "")),
                        json.dumps(event, sort_keys=True),
                    ),
                )
            connection.commit()

        if self.json_path:
            record = {
                "kind": "run",
                "run_id": run_id,
                "metrics": [item.to_dict() for item in metric_list],
                "events": event_list,
            }
            with self.json_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, sort_keys=True) + "\n")

    def export(self, *, kind: str, limit: int = 50) -> list[dict[str, Any]]:
        self.initialize()
        if kind not in {"metrics", "events"}:
            raise ValueError("kind must be metrics or events")
        table = "repo_metrics" if kind == "metrics" else "events"
        with sqlite3.connect(self.sqlite_path) as connection:
            rows = connection.execute(
                f"SELECT payload_json FROM {table} ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [json.loads(row[0]) for row in rows]
