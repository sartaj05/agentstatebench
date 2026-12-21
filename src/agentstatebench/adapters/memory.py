"""Memory-store contracts and the local in-memory implementation."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol


class MemoryStore(Protocol):
    """Minimal key/value contract for agent memory backends."""

    def get(self, key: str) -> str | None:
        """Return a remembered value, or ``None`` when the key is absent."""

    def set(self, key: str, value: str) -> None:
        """Store or replace a remembered value."""

    def delete(self, key: str) -> bool:
        """Delete a key and return whether it existed."""

    def clear(self) -> None:
        """Delete all remembered values."""

    def snapshot(self) -> dict[str, str]:
        """Return a copy of all remembered values."""

    def replace(self, values: Mapping[str, str]) -> None:
        """Replace the store contents with portable state."""


class InMemoryMemoryStore:
    """Deterministic memory backend for local development and CI."""

    def __init__(self, initial: Mapping[str, str] | None = None) -> None:
        self._values: dict[str, str] = {}
        if initial is not None:
            self.replace(initial)

    def get(self, key: str) -> str | None:
        return self._values.get(key)

    def set(self, key: str, value: str) -> None:
        self._values[key] = value

    def delete(self, key: str) -> bool:
        return self._values.pop(key, None) is not None

    def clear(self) -> None:
        self._values.clear()

    def snapshot(self) -> dict[str, str]:
        return dict(self._values)

    def replace(self, values: Mapping[str, str]) -> None:
        self._values = dict(values)


class SqliteMemoryStore:
    """SQLite-backed memory store with the same contract as the local store."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        if not str(path):
            raise ValueError("SQLite memory path must be non-empty")
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.path)
        self._connection.execute(
            "CREATE TABLE IF NOT EXISTS memories ("
            "key TEXT PRIMARY KEY, value TEXT NOT NULL"
            ")"
        )
        self._connection.commit()

    def get(self, key: str) -> str | None:
        row = self._connection.execute(
            "SELECT value FROM memories WHERE key = ?", (key,)
        ).fetchone()
        return None if row is None else str(row[0])

    def set(self, key: str, value: str) -> None:
        self._connection.execute(
            "INSERT INTO memories (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        self._connection.commit()

    def delete(self, key: str) -> bool:
        cursor = self._connection.execute("DELETE FROM memories WHERE key = ?", (key,))
        self._connection.commit()
        return cursor.rowcount > 0

    def clear(self) -> None:
        self._connection.execute("DELETE FROM memories")
        self._connection.commit()

    def snapshot(self) -> dict[str, str]:
        rows = self._connection.execute(
            "SELECT key, value FROM memories ORDER BY key"
        ).fetchall()
        return {str(key): str(value) for key, value in rows}

    def replace(self, values: Mapping[str, str]) -> None:
        with self._connection:
            self._connection.execute("DELETE FROM memories")
            self._connection.executemany(
                "INSERT INTO memories (key, value) VALUES (?, ?)", values.items()
            )

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "SqliteMemoryStore":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()

