"""Benchmark orchestration: migrate selected state, run scenarios, compare results."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import datetime, timezone
from typing import Callable

from .comparison import compare_observations
from .models import AgentObservation, BenchmarkReport, Scenario, ScenarioComparison, StateSnapshot
from .reporting.metrics import latency_percentiles

_STATE_COMPONENTS = ("memories", "permissions", "tools")


def _safe_state(adapter) -> StateSnapshot:
    try:
        return adapter.export_state()
    except Exception:
        return StateSnapshot()


def _close_adapter(adapter) -> None:
    close = getattr(adapter, "close", None)
    if callable(close):
        close()


def _run_adapter(adapter, scenario: Scenario) -> AgentObservation:
    retries = scenario.metadata.get("retries", 0)
    if isinstance(retries, bool) or not isinstance(retries, int) or retries < 0:
        raise ValueError(f"Scenario {scenario.id!r} retries must be a non-negative integer")
    attempts = retries + 1
    retry_delay_ms = scenario.metadata.get("retry_delay_ms", 0)
    if (
        isinstance(retry_delay_ms, bool)
        or not isinstance(retry_delay_ms, (int, float))
        or retry_delay_ms < 0
    ):
        raise ValueError(f"Scenario {scenario.id!r} retry_delay_ms must be non-negative")
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            observation = adapter.run(scenario)
            return replace(observation, attempts=attempt)
        except Exception as exc:
            last_error = exc
            if attempt < attempts and retry_delay_ms:
                time.sleep(retry_delay_ms / 1000)
    assert last_error is not None
    return AgentObservation(
        output="",
        state=_safe_state(adapter),
        error=f"{type(last_error).__name__}: {last_error}",
        attempts=attempts,
    )


def _aggregate_metrics(comparisons: list[ScenarioComparison]) -> dict[str, float | int]:
    count = len(comparisons)
    source_latency = sum(item.source.latency_ms for item in comparisons)
    target_latency = sum(item.target.latency_ms for item in comparisons)
    source_tokens = sum(item.source.token_count or 0 for item in comparisons)
    target_tokens = sum(item.target.token_count or 0 for item in comparisons)
    metrics: dict[str, float | int] = {
        "scenario_count": count,
        "source_total_latency_ms": round(source_latency, 3),
        "target_total_latency_ms": round(target_latency, 3),
        "source_average_latency_ms": round(source_latency / count, 3) if count else 0.0,
        "target_average_latency_ms": round(target_latency / count, 3) if count else 0.0,
        "source_total_tokens": source_tokens,
        "target_total_tokens": target_tokens,
        "source_error_count": sum(item.source.error is not None for item in comparisons),
        "target_error_count": sum(item.target.error is not None for item in comparisons),
        "source_total_attempts": sum(item.source.attempts for item in comparisons),
        "target_total_attempts": sum(item.target.attempts for item in comparisons),
        "source_retry_count": sum(max(item.source.attempts - 1, 0) for item in comparisons),
        "target_retry_count": sum(max(item.target.attempts - 1, 0) for item in comparisons),
    }
    metrics.update(
        {f"source_{key}": value for key, value in latency_percentiles(
            item.source.latency_ms for item in comparisons
        ).items()}
    )
    metrics.update(
        {f"target_{key}": value for key, value in latency_percentiles(
            item.target.latency_ms for item in comparisons
        ).items()}
    )
    return metrics


def _migration_summary(
    source_state: StateSnapshot,
    target_before: StateSnapshot,
    target_after: StateSnapshot,
    components: tuple[str, ...],
    *,
    applied: bool,
    dry_run: bool,
) -> dict[str, object]:
    source_values = source_state.to_dict()
    target_values = target_before.to_dict()
    changes = {
        component: source_values[component] != target_values[component] for component in components
    }
    return {
        "components": list(components),
        "applied": applied,
        "dry_run": dry_run,
        "changed_components": [component for component, changed in changes.items() if changed],
        "changes": changes,
        "source_fingerprint": source_state.fingerprint(),
        "target_before_fingerprint": target_before.fingerprint(),
        "target_after_fingerprint": target_after.fingerprint(),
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
        apply_migration: bool = True,
        dry_run: bool = False,
        close_adapters: bool = True,
        repeat: int = 1,
        isolate_scenarios: bool = False,
        fail_fast: bool = False,
    ) -> None:
        self.source = source
        self.target = target
        self.scenarios = scenarios
        self.project = project
        self.migration_components = migration_components
        self.on_scenario = on_scenario
        self.apply_migration = apply_migration
        self.dry_run = dry_run
        self.close_adapters = close_adapters
        if isinstance(repeat, bool) or repeat < 1:
            raise ValueError("repeat must be a positive integer")
        self.repeat = repeat
        self.isolate_scenarios = isolate_scenarios
        self.fail_fast = fail_fast

    def run(self) -> BenchmarkReport:
        try:
            return self._run()
        finally:
            if self.close_adapters:
                _close_adapter(self.source)
                _close_adapter(self.target)

    def _run(self) -> BenchmarkReport:
        started_at = datetime.now(timezone.utc).isoformat()
        unknown_components = set(self.migration_components) - set(_STATE_COMPONENTS)
        if unknown_components:
            raise ValueError(
                f"Unsupported state component(s): {', '.join(sorted(unknown_components))}"
            )
        source_state = self.source.export_state()
        target_before = self.target.export_state()
        should_apply = self.apply_migration and not self.dry_run
        migration_error: str | None = None
        if should_apply:
            try:
                self.target.import_state(source_state, self.migration_components)
            except Exception as exc:
                migration_error = f"{type(exc).__name__}: {exc}"
        target_after = self.target.export_state()

        comparisons: list[ScenarioComparison] = []
        stop_after_failure = False
        for iteration in range(1, self.repeat + 1):
            for scenario in self.scenarios:
                if self.isolate_scenarios:
                    self.source.import_state(source_state, _STATE_COMPONENTS)
                    self.target.import_state(target_after, _STATE_COMPONENTS)
                source_observation = _run_adapter(self.source, scenario)
                target_observation = _run_adapter(self.target, scenario)
                comparison = compare_observations(scenario, source_observation, target_observation)
                comparison = replace(comparison, iteration=iteration)
                comparisons.append(comparison)
                if self.on_scenario is not None:
                    self.on_scenario(scenario, comparison)
                if self.fail_fast and not comparison.passed:
                    stop_after_failure = True
                    break
            if stop_after_failure:
                break

        return BenchmarkReport(
            project=self.project,
            started_at=started_at,
            finished_at=datetime.now(timezone.utc).isoformat(),
            migration_components=self.migration_components,
            comparisons=tuple(comparisons),
            source_adapter=self.source.name,
            target_adapter=self.target.name,
            metrics=_aggregate_metrics(comparisons),
            migration=_migration_summary(
                source_state,
                target_before,
                target_after,
                self.migration_components,
                applied=should_apply,
                dry_run=self.dry_run,
            ),
            migration_error=migration_error,
        )


def run_scenario(source, target, scenario: Scenario) -> tuple[AgentObservation, AgentObservation]:
    """Run one scenario against both adapters; useful for adapter integrations."""

    return _run_adapter(source, scenario), _run_adapter(target, scenario)

