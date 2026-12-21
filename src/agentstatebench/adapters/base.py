"""Adapter contract for connecting AgentStateBench to real agents."""

from __future__ import annotations

from typing import Iterable, Protocol

from ..models import AgentObservation, Scenario, StateSnapshot


class AgentAdapter(Protocol):
    """Minimal contract an agent integration must implement."""

    @property
    def name(self) -> str:
        """Human-readable adapter name."""

    def run(self, scenario: Scenario) -> AgentObservation:
        """Execute a scenario and return the resulting output and state."""

    def export_state(self) -> StateSnapshot:
        """Return state that can be migrated to another adapter."""

    def import_state(self, state: StateSnapshot, components: Iterable[str]) -> None:
        """Import only the requested state components."""

    def close(self) -> None:
        """Release adapter resources when the runner is finished."""

