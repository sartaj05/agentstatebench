"""Memory-store contracts and the local in-memory implementation."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol


def _namespace(value: str) -> str:
    value = str(value).strip()
    if not value:
        raise ValueError("Memory namespace must be non-empty")
    return value


class MemoryStore(Protocol):
    """Minimal key/value contract for agent memory backends."""

    def get(self, key: str, namespace: str = "default") -> str | None:
        """Return a remembered value, or ``None`` when the key is absent."""

    def set(self, key: str, value: str, namespace: str = "default") -> None:
        """Store or replace a remembered value."""

    def delete(self, key: str, namespace: str = "default") -> bool:
        """Delete a key and return whether it existed."""

    def clear(self, namespace: str = "default") -> None:
        """Delete all remembered values."""

    def snapshot(self, namespace: str = "default") -> dict[str, str]:
        """Return a copy of all remembered values."""

    def keys(self, namespace: str = "default") -> tuple[str, ...]:
        """Return memory keys in deterministic order."""

    def items(self, namespace: str = "default") -> tuple[tuple[str, str], ...]:
        """Return memory items in deterministic key order."""

    def namespaces(self) -> tuple[str, ...]:
        """Return known namespaces in deterministic order."""

    def replace(self, values: Mapping[str, str], namespace: str = "default") -> None:
        """Replace the store contents with portable state."""


class InMemoryMemoryStore:
    """Deterministic memory backend for local development and CI."""

    def __init__(self, initial: Mapping[str, str] | None = None) -> None:
        self._values: dict[str, dict[str, str]] = {"default": {}}
        if initial is not None:
            self.replace(initial)

    def get(self, key: str, namespace: str = "default") -> str | None:
        return self._values.setdefault(_namespace(namespace), {}).get(key)

    def set(self, key: str, value: str, namespace: str = "default") -> None:
        self._values.setdefault(_namespace(namespace), {})[key] = value

    def delete(self, key: str, namespace: str = "default") -> bool:
        return self._values.setdefault(_namespace(namespace), {}).pop(key, None) is not None

    def clear(self, namespace: str = "default") -> None:
        self._values.setdefault(_namespace(namespace), {}).clear()

    def snapshot(self, namespace: str = "default") -> dict[str, str]:
        return dict(self._values.setdefault(_namespace(namespace), {}))

    def keys(self, namespace: str = "default") -> tuple[str, ...]:
        return tuple(sorted(self._values.setdefault(_namespace(namespace), {})))

    def items(self, namespace: str = "default") -> tuple[tuple[str, str], ...]:
        values = self._values.setdefault(_namespace(namespace), {})
        return tuple((key, values[key]) for key in sorted(values))

    def namespaces(self) -> tuple[str, ...]:
        return tuple(sorted(self._values))

    def replace(self, values: Mapping[str, str], namespace: str = "default") -> None:
        self._values[_namespace(namespace)] = dict(values)


class SqliteMemoryStore:
    """SQLite-backed memory store with the same contract as the local store."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        if not str(path):
            raise ValueError("SQLite memory path must be non-empty")
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.path)
        columns = {
            str(row[1])
            for row in self._connection.execute("PRAGMA table_info(memories)").fetchall()
        }
        if columns and "namespace" not in columns:
            self._connection.execute("ALTER TABLE memories RENAME TO memories_legacy")
            columns = set()
        if not columns:
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS memories ("
                "namespace TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, "
                "PRIMARY KEY(namespace, key)"
                ")"
            )
            if self._table_exists("memories_legacy"):
                self._connection.execute(
                    "INSERT INTO memories (namespace, key, value) "
                    "SELECT 'default', key, value FROM memories_legacy"
                )
                self._connection.execute("DROP TABLE memories_legacy")
        self._connection.commit()

    def _table_exists(self, name: str) -> bool:
        row = self._connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        ).fetchone()
        return row is not None

    def get(self, key: str, namespace: str = "default") -> str | None:
        row = self._connection.execute(
            "SELECT value FROM memories WHERE namespace = ? AND key = ?",
            (_namespace(namespace), key),
        ).fetchone()
        return None if row is None else str(row[0])

    def set(self, key: str, value: str, namespace: str = "default") -> None:
        self._connection.execute(
            "INSERT INTO memories (namespace, key, value) VALUES (?, ?, ?) "
            "ON CONFLICT(namespace, key) DO UPDATE SET value = excluded.value",
            (_namespace(namespace), key, value),
        )
        self._connection.commit()

    def delete(self, key: str, namespace: str = "default") -> bool:
        cursor = self._connection.execute(
            "DELETE FROM memories WHERE namespace = ? AND key = ?",
            (_namespace(namespace), key),
        )
        self._connection.commit()
        return cursor.rowcount > 0

    def clear(self, namespace: str = "default") -> None:
        self._connection.execute(
            "DELETE FROM memories WHERE namespace = ?", (_namespace(namespace),)
        )
        self._connection.commit()

    def snapshot(self, namespace: str = "default") -> dict[str, str]:
        rows = self._connection.execute(
            "SELECT key, value FROM memories WHERE namespace = ? ORDER BY key",
            (_namespace(namespace),),
        ).fetchall()
        return {str(key): str(value) for key, value in rows}

    def keys(self, namespace: str = "default") -> tuple[str, ...]:
        rows = self._connection.execute(
            "SELECT key FROM memories WHERE namespace = ? ORDER BY key",
            (_namespace(namespace),),
        ).fetchall()
        return tuple(str(row[0]) for row in rows)

    def items(self, namespace: str = "default") -> tuple[tuple[str, str], ...]:
        rows = self._connection.execute(
            "SELECT key, value FROM memories WHERE namespace = ? ORDER BY key",
            (_namespace(namespace),),
        ).fetchall()
        return tuple((str(key), str(value)) for key, value in rows)

    def namespaces(self) -> tuple[str, ...]:
        rows = self._connection.execute(
            "SELECT DISTINCT namespace FROM memories ORDER BY namespace"
        ).fetchall()
        return tuple(str(row[0]) for row in rows)

    def replace(self, values: Mapping[str, str], namespace: str = "default") -> None:
        with self._connection:
            namespace = _namespace(namespace)
            self._connection.execute(
                "DELETE FROM memories WHERE namespace = ?", (namespace,)
            )
            self._connection.executemany(
                "INSERT INTO memories (namespace, key, value) VALUES (?, ?, ?)",
                ((namespace, key, value) for key, value in values.items()),
            )

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "SqliteMemoryStore":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()


def export_memory_json(
    store: MemoryStore,
    path: str | Path,
    *,
    namespace: str = "default",
) -> Path:
    """Write one memory namespace as deterministic JSON."""

    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(store.snapshot(namespace), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return output_path


def import_memory_json(
    store: MemoryStore,
    path: str | Path,
    *,
    namespace: str = "default",
) -> None:
    """Replace one memory namespace from a JSON object file."""

    input_path = Path(path)
    try:
        data = json.loads(input_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid memory JSON in {input_path}: {exc.msg}") from exc
    if not isinstance(data, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in data.items()
    ):
        raise ValueError("Memory JSON must be an object with string keys and values")
    store.replace(data, namespace)

