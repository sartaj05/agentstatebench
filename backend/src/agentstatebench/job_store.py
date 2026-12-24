"""SQLite persistence for local API benchmark jobs."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from threading import Lock
from typing import Any


class SQLiteJobStore:
    """Persist background job snapshots without requiring a separate database service."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = Lock()
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    progress INTEGER NOT NULL,
                    current_scenario TEXT,
                    report_json TEXT,
                    error TEXT,
                    request_json TEXT,
                    attempt INTEGER NOT NULL DEFAULT 1,
                    max_attempts INTEGER NOT NULL DEFAULT 1,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(jobs)")
            }
            migrations = {
                "request_json": "ALTER TABLE jobs ADD COLUMN request_json TEXT",
                "attempt": "ALTER TABLE jobs ADD COLUMN attempt INTEGER NOT NULL DEFAULT 1",
                "max_attempts": (
                    "ALTER TABLE jobs ADD COLUMN max_attempts INTEGER NOT NULL DEFAULT 1"
                ),
            }
            for column, statement in migrations.items():
                if column not in columns:
                    connection.execute(statement)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def save(self, job: dict[str, Any]) -> None:
        now = time.time()
        report = job.get("report")
        with self.lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO jobs (
                    job_id, status, progress, current_scenario, report_json, error,
                    request_json, attempt, max_attempts, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    status = excluded.status,
                    progress = excluded.progress,
                    current_scenario = excluded.current_scenario,
                    report_json = excluded.report_json,
                    error = excluded.error,
                    request_json = excluded.request_json,
                    attempt = excluded.attempt,
                    max_attempts = excluded.max_attempts,
                    updated_at = excluded.updated_at
                """,
                (
                    job["job_id"],
                    job["status"],
                    job["progress"],
                    job.get("current_scenario"),
                    json.dumps(report) if report is not None else None,
                    job.get("error"),
                    json.dumps(job.get("request")) if job.get("request") is not None else None,
                    job.get("attempt", 1),
                    job.get("max_attempts", 1),
                    now,
                    now,
                ),
            )

    def list_jobs(self) -> list[dict[str, Any]]:
        with self.lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM jobs ORDER BY created_at ASC"
            ).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def delete(self, job_id: str) -> None:
        with self.lock, self._connect() as connection:
            connection.execute("DELETE FROM jobs WHERE job_id = ?", (job_id,))

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        report = json.loads(row["report_json"]) if row["report_json"] else None
        request = json.loads(row["request_json"]) if row["request_json"] else None
        return {
            "job_id": row["job_id"],
            "status": row["status"],
            "progress": row["progress"],
            "current_scenario": row["current_scenario"],
            "report": report,
            "error": row["error"],
            "request": request,
            "attempt": row["attempt"],
            "max_attempts": row["max_attempts"],
        }
