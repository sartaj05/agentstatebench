"""Benchmark orchestration: migrate selected state, run scenarios, compare results."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from .comparison import compare_observations
from .models import AgentObservation, BenchmarkReport, Scenario, ScenarioComparison


class BenchmarkRunner:
    """Execute the same scenarios against a source and target adapter."""

    def __init__(
        self,
        source,
        target,
        scenarios: tuple[Scenario, ...],
        *,
        project: str = "AgentStateBench benchmark",
        migration_components: tuple[str, ...] = ("memories",),
        on_scenario: Callable[[Scenario, ScenarioComparison], None] | None = None,
    ) -> None:
        self.source = source
        self.target = target
        self.scenarios = scenarios
        self.project = project
        self.migration_components = migration_components
        self.on_scenario = on_scenario

    def run(self) -> BenchmarkReport:
        started_at = datetime.now(timezone.utc).isoformat()
        self.target.import_state(self.source.export_state(), self.migration_components)

        comparisons: list[ScenarioComparison] = []
        for scenario in self.scenarios:
            source_observation = self.source.run(scenario)
            target_observation = self.target.run(scenario)
            comparison = compare_observations(scenario, source_observation, target_observation)
            comparisons.append(comparison)
            if self.on_scenario is not None:
                self.on_scenario(scenario, comparison)

        return BenchmarkReport(
            project=self.project,
            started_at=started_at,
            finished_at=datetime.now(timezone.utc).isoformat(),
            migration_components=self.migration_components,
            comparisons=tuple(comparisons),
            source_adapter=self.source.name,
            target_adapter=self.target.name,
        )


def run_scenario(source, target, scenario: Scenario) -> tuple[AgentObservation, AgentObservation]:
    """Run one scenario against both adapters; useful for adapter integrations."""

    return source.run(scenario), target.run(scenario)

