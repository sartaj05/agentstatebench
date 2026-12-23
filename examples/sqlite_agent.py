"""Runnable SQLite-backed AgentStateBench adapter example."""

from __future__ import annotations

import json
import re
import tempfile
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from agentstatebench.adapters.memory import SqliteMemoryStore
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot
from agentstatebench.runner import BenchmarkRunner


class SqliteAgentAdapter:
    """Deterministic agent whose memory survives process and adapter restarts."""

    def __init__(self, config: dict[str, Any], *, name: str) -> None:
        self._name = name
        self._namespace = str(config.get("memory_namespace", "default")).strip()
        if not self._namespace:
            raise ValueError("memory_namespace must be non-empty")
        self._memory = SqliteMemoryStore(config.get("memory_path", ":memory:"))
        seed_memories = {
            str(key): str(value) for key, value in config.get("memories", {}).items()
        }
        if seed_memories and not self._memory.snapshot(self._namespace):
            self._memory.replace(seed_memories, self._namespace)
        self._permissions = {str(item) for item in config.get("permissions", [])}
        self._tools = {str(item) for item in config.get("tools", [])}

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

        if remember_match:
            key, value = remember_match.groups()
            self._memory.set(key, value, self._namespace)
            output = f"remembered {key}"
        elif recall_match:
            key = recall_match.group(1)
            output = self._memory.get(key, self._namespace) or "not found"
        elif normalized == "clear memory":
            self._memory.clear(self._namespace)
            output = "memory cleared"
        elif normalized == "describe permissions":
            output = ",".join(sorted(self._permissions)) or "none"
        elif normalized.startswith("use tool "):
            tool_name = prompt.split(maxsplit=2)[2]
            if tool_name in self._tools:
                tool_calls = (tool_name,)
                output = f"tool:{tool_name} available"
            else:
                output = f"tool:{tool_name} unavailable"
        else:
            output = f"sqlite: {prompt}"

        return AgentObservation(
            output=output,
            state=self.export_state(),
            tool_calls=tool_calls,
            latency_ms=(time.perf_counter() - started) * 1000,
            token_count=len(output.split()),
        )

    def export_state(self) -> StateSnapshot:
        return StateSnapshot(
            memories=self._memory.snapshot(self._namespace),
            permissions=tuple(sorted(self._permissions)),
            tools=tuple(sorted(self._tools)),
        )

    def import_state(self, state: StateSnapshot, components: Iterable[str]) -> None:
        for component in components:
            if component == "memories":
                self._memory.replace(state.memories, self._namespace)
            elif component == "permissions":
                self._permissions = set(state.permissions)
            elif component == "tools":
                self._tools = set(state.tools)
            else:
                raise ValueError(f"Unsupported state component: {component}")

    def close(self) -> None:
        self._memory.close()


def build_sqlite_adapter(config: dict[str, Any], name: str) -> SqliteAgentAdapter:
    """Factory-shaped builder for use in an application or integration test."""

    return SqliteAgentAdapter(config, name=name)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="agentstatebench-sqlite-example-") as temp_dir:
        source_path = Path(temp_dir) / "source.db"
        target_path = Path(temp_dir) / "target.db"
        source = SqliteAgentAdapter(
            {
                "memory_path": source_path,
                "memories": {"favorite_color": "blue"},
                "permissions": ["memory.read"],
                "tools": ["calculator"],
            },
            name="sqlite-source",
        )
        target = SqliteAgentAdapter(
            {
                "memory_path": target_path,
                "permissions": ["memory.read"],
                "tools": ["calculator"],
            },
            name="sqlite-target",
        )
        scenario = Scenario.from_dict(
            {
                "id": "sqlite-memory-recall",
                "category": "memory",
                "prompt": "recall favorite_color",
                "expected": "blue",
            }
        )
        report = BenchmarkRunner(
            source,
            target,
            (scenario,),
            project="SQLite adapter example",
            migration_components=("memories",),
        ).run()
        print(json.dumps(report.to_dict(), indent=2))
        return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
