"""Memory-store contracts and the local in-memory implementation."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol


class MemoryStore(Protocol):
    """Minimal key/value contract for agent memory backends."""

    def get(self, key: str) -> str | None:
        """Return a remembered value, or ``None`` when the key is absent."""

    def set(self, key: str, value: str) -> None:
        """Store or replace a remembered value."""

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

    def snapshot(self) -> dict[str, str]:
        return dict(self._values)

    def replace(self, values: Mapping[str, str]) -> None:
        self._values = dict(values)

