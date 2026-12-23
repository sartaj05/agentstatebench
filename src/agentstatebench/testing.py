"""Reusable contract assertions for AgentStateBench adapter integrations."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .adapters.base import AgentAdapter
from .models import AgentObservation, Scenario, StateSnapshot, TestCategory

AdapterFactory = Callable[[dict[str, Any], str], AgentAdapter]


def assert_adapter_contract(factory: AdapterFactory) -> None:
    """Assert the lifecycle and state round-trip contract for one adapter factory.

    Integration projects can call this helper from their own test suite with a builder
    that accepts the same ``(config, name)`` arguments as ``register_adapter``.
    """

    source_config = {
        "memories": {"contract_key": "contract_value"},
        "permissions": ["contract.read"],
        "tools": ["contract-tool"],
    }
    target_config = {
        "memories": {},
        "permissions": [],
        "tools": [],
    }
    source = factory(source_config, "contract-source")
    target = factory(target_config, "contract-target")
    try:
        if not source.name or not target.name:
            raise AssertionError("Adapter names must be non-empty")

        scenario = Scenario(
            id="adapter-contract",
            category=TestCategory.BEHAVIOR,
            prompt="contract check",
        )
        observation = source.run(scenario)
        if not isinstance(observation, AgentObservation):
            raise AssertionError("Adapter run() must return AgentObservation")
        if not isinstance(observation.state, StateSnapshot):
            raise AssertionError("AgentObservation.state must be StateSnapshot")

        state = source.export_state()
        if not isinstance(state, StateSnapshot):
            raise AssertionError("Adapter export_state() must return StateSnapshot")

        for component in ("memories", "permissions", "tools"):
            target.import_state(state, (component,))
            imported_state = target.export_state()
            if getattr(imported_state, component) != getattr(state, component):
                raise AssertionError(f"Adapter failed to import state component: {component}")

        try:
            target.import_state(state, ("unsupported",))
        except (KeyError, NotImplementedError, ValueError):
            pass
        else:
            raise AssertionError("Adapter must reject unsupported state components")
    finally:
        source.close()
        target.close()
