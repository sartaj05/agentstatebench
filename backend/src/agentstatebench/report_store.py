"""SQLite persistence for benchmark reports served by the local API."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from threading import Lock
from typing import Any


class SQLiteReportStore:
    """Persist complete report JSON documents for restart-safe API reads."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = Lock()
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS reports (
                    run_id TEXT PRIMARY KEY,
                    report_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def save(self, report: dict[str, Any]) -> None:
        with self.lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO reports (run_id, report_json, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET report_json = excluded.report_json
                """,
                (str(report["run_id"]), json.dumps(report), time.time()),
            )

    def list_reports(self) -> list[dict[str, Any]]:
        with self.lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT report_json FROM reports ORDER BY created_at ASC"
            ).fetchall()
        return [json.loads(row["report_json"]) for row in rows]

    def delete(self, run_id: str) -> bool:
        with self.lock, self._connect() as connection:
            cursor = connection.execute("DELETE FROM reports WHERE run_id = ?", (run_id,))
            return cursor.rowcount > 0
