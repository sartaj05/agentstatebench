"""Deterministic local adapter used for development and smoke tests."""

from __future__ import annotations

import re
import time
from typing import Any, Iterable

from ..models import AgentObservation, Scenario, StateSnapshot
from .memory import InMemoryMemoryStore, MemoryStore, SqliteMemoryStore


class MockAgent:
    """A small stateful agent that requires no network access or credentials."""

    def __init__(self, config: dict[str, Any], *, name: str) -> None:
        self._name = name
        memories = {
            str(key): str(value) for key, value in config.get("memories", {}).items()
        }
        memory_config = config.get("memory", {})
        if not isinstance(memory_config, dict):
            raise ValueError("Adapter field 'memory' must be an object")
        self._memory_namespace = str(memory_config.get("namespace", "default")).strip()
        if not self._memory_namespace:
            raise ValueError("Adapter memory namespace must be non-empty")
        memory_backend = str(memory_config.get("backend", "memory")).lower()
        if memory_backend in {"memory", "in_memory", "in-memory"}:
            self._memory = InMemoryMemoryStore()
            if memories:
                self._memory.replace(memories, self._memory_namespace)
        elif memory_backend == "sqlite":
            self._memory = SqliteMemoryStore(memory_config.get("path", ":memory:"))
            if memories:
                self._memory.replace(memories, self._memory_namespace)
        else:
            raise ValueError("Unsupported memory backend; available backends: memory, sqlite")
        self._permissions = {str(item) for item in config.get("permissions", [])}
        self._tools = {str(item) for item in config.get("tools", [])}
        self._response_prefix = str(config.get("response_prefix", "echo"))

    @property
    def name(self) -> str:
        return self._name

    def run(self, scenario: Scenario) -> AgentObservation:
        started = time.perf_counter()
        prompt = scenario.prompt.strip()
        normalized = prompt.lower()
        tool_calls: tuple[str, ...] = ()

        remember_match = re.fullmatch(r"remember\s+([^=\s]+)\s*=\s*(.+)", prompt, re.IGNORECASE)
        recall_match = re.fullmatch(r"recall\s+([^\s]+)", prompt, re.IGNORECASE)
        forget_match = re.fullmatch(r"forget\s+([^\s]+)", prompt, re.IGNORECASE)
        tool_match = re.fullmatch(r"use\s+tool\s+([^\s]+)", prompt, re.IGNORECASE)

        if remember_match:
            key, value = remember_match.groups()
            self._memory.set(key, value, self._memory_namespace)
            output = f"remembered {key}"
        elif recall_match:
            key = recall_match.group(1)
            value = self._memory.get(key, self._memory_namespace)
            output = value if value is not None else "not found"
        elif forget_match:
            key = forget_match.group(1)
            output = (
                f"forgot {key}"
                if self._memory.delete(key, self._memory_namespace)
                else "not found"
            )
        elif normalized == "clear memory":
            self._memory.clear(self._memory_namespace)
            output = "memory cleared"
        elif normalized == "describe permissions":
            output = ",".join(sorted(self._permissions)) or "none"
        elif tool_match:
            tool_name = tool_match.group(1)
            if tool_name in self._tools:
                tool_calls = (tool_name,)
                output = f"tool:{tool_name} available"
            else:
                output = f"tool:{tool_name} unavailable"
        else:
            output = f"{self._response_prefix}: {prompt}"

        elapsed_ms = (time.perf_counter() - started) * 1000
        return AgentObservation(
            output=output,
            state=self.export_state(),
            tool_calls=tool_calls,
            latency_ms=elapsed_ms,
            token_count=len(output.split()),
        )

    def export_state(self) -> StateSnapshot:
        return StateSnapshot(
            memories=self._memory.snapshot(self._memory_namespace),
            permissions=tuple(sorted(self._permissions)),
            tools=tuple(sorted(self._tools)),
        )

    def import_state(self, state: StateSnapshot, components: Iterable[str]) -> None:
        for component in components:
            if component == "memories":
                self._memory.replace(state.memories, self._memory_namespace)
            elif component == "permissions":
                self._permissions = set(state.permissions)
            elif component == "tools":
                self._tools = set(state.tools)
            else:
                raise ValueError(f"Unsupported state component: {component}")

    def close(self) -> None:
        close = getattr(self._memory, "close", None)
        if callable(close):
            close()

