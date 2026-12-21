"""Benchmark orchestration: migrate selected state, run scenarios, compare results."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from .comparison import compare_observations
from .models import AgentObservation, BenchmarkReport, Scenario, ScenarioComparison, StateSnapshot


def _safe_state(adapter) -> StateSnapshot:
    try:
        return adapter.export_state()
    except Exception:
        return StateSnapshot()


def _run_adapter(adapter, scenario: Scenario) -> AgentObservation:
    try:
        return adapter.run(scenario)
    except Exception as exc:
        return AgentObservation(
            output="",
            state=_safe_state(adapter),
            error=f"{type(exc).__name__}: {exc}",
        )


def _aggregate_metrics(comparisons: list[ScenarioComparison]) -> dict[str, float | int]:
    count = len(comparisons)
    source_latency = sum(item.source.latency_ms for item in comparisons)
    target_latency = sum(item.target.latency_ms for item in comparisons)
    source_tokens = sum(item.source.token_count or 0 for item in comparisons)
    target_tokens = sum(item.target.token_count or 0 for item in comparisons)
    return {
        "scenario_count": count,
        "source_total_latency_ms": round(source_latency, 3),
        "target_total_latency_ms": round(target_latency, 3),
        "source_average_latency_ms": round(source_latency / count, 3) if count else 0.0,
        "target_average_latency_ms": round(target_latency / count, 3) if count else 0.0,
        "source_total_tokens": source_tokens,
        "target_total_tokens": target_tokens,
        "source_error_count": sum(item.source.error is not None for item in comparisons),
        "target_error_count": sum(item.target.error is not None for item in comparisons),
    }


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
            source_observation = _run_adapter(self.source, scenario)
            target_observation = _run_adapter(self.target, scenario)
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
            metrics=_aggregate_metrics(comparisons),
        )


def run_scenario(source, target, scenario: Scenario) -> tuple[AgentObservation, AgentObservation]:
    """Run one scenario against both adapters; useful for adapter integrations."""

    return _run_adapter(source, scenario), _run_adapter(target, scenario)

