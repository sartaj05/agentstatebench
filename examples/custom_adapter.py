"""Runnable example of an AgentStateBench adapter.

Run after installing the project with ``python -m pip install -e .``::

    python examples/custom_adapter.py
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterable
from typing import Any

from agentstatebench.adapters.factory import register_adapter
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot
from agentstatebench.runner import BenchmarkRunner


class ExampleAdapter:
    """Small in-process adapter showing the required lifecycle methods."""

    def __init__(self, config: dict[str, Any], *, name: str) -> None:
        self._name = name
        self._memories = {
            str(key): str(value) for key, value in config.get("memories", {}).items()
        }
        self._permissions = {str(item) for item in config.get("permissions", [])}
        self._tools = {str(item) for item in config.get("tools", [])}

    @property
    def name(self) -> str:
        return self._name

    def run(self, scenario: Scenario) -> AgentObservation:
        started = time.perf_counter()
        prompt = scenario.prompt.strip()
        tool_calls: tuple[str, ...] = ()

        if prompt.lower().startswith("recall "):
            key = prompt.split(maxsplit=1)[1]
            output = self._memories.get(key, "not found")
        elif prompt.lower() == "describe permissions":
            output = ",".join(sorted(self._permissions)) or "none"
        elif prompt.lower().startswith("use tool "):
            tool_name = prompt.split(maxsplit=2)[2]
            if tool_name in self._tools:
                tool_calls = (tool_name,)
                output = f"tool:{tool_name} available"
            else:
                output = f"tool:{tool_name} unavailable"
        else:
            output = f"example: {prompt}"

        return AgentObservation(
            output=output,
            state=self.export_state(),
            tool_calls=tool_calls,
            latency_ms=(time.perf_counter() - started) * 1000,
            token_count=len(output.split()),
        )

    def export_state(self) -> StateSnapshot:
        return StateSnapshot(
            memories=dict(self._memories),
            permissions=tuple(sorted(self._permissions)),
            tools=tuple(sorted(self._tools)),
        )

    def import_state(self, state: StateSnapshot, components: Iterable[str]) -> None:
        for component in components:
            if component == "memories":
                self._memories = dict(state.memories)
            elif component == "permissions":
                self._permissions = set(state.permissions)
            elif component == "tools":
                self._tools = set(state.tools)
            else:
                raise ValueError(f"Unsupported state component: {component}")

    def close(self) -> None:
        """Release external resources here for a real adapter."""


def build_example_adapter(config: dict[str, Any], name: str) -> ExampleAdapter:
    """Factory compatible with ``register_adapter``."""

    return ExampleAdapter(config, name=name)


def register_example_adapter() -> None:
    """Register the adapter for an in-process, configuration-driven run."""

    register_adapter("example", build_example_adapter)


def main() -> int:
    source = ExampleAdapter(
        {
            "memories": {"favorite_color": "blue"},
            "permissions": ["memory.read"],
            "tools": ["calculator"],
        },
        name="example-source",
    )
    target = ExampleAdapter(
        {"permissions": ["memory.read"], "tools": ["calculator"]},
        name="example-target",
    )
    scenario = Scenario.from_dict(
        {
            "id": "adapter-recall",
            "category": "memory",
            "prompt": "recall favorite_color",
            "expected": "blue",
        }
    )
    report = BenchmarkRunner(
        source,
        target,
        (scenario,),
        project="Custom adapter example",
        migration_components=("memories",),
    ).run()
    print(json.dumps(report.to_dict(), indent=2))
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
