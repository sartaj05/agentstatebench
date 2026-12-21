"""Comparison rules for benchmark observations."""

from __future__ import annotations

import re

from .models import AgentObservation, Scenario, ScenarioComparison, TestCategory


def _normalize_output(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).casefold()


def compare_observations(
    scenario: Scenario,
    source: AgentObservation,
    target: AgentObservation,
) -> ScenarioComparison:
    """Compare observations using strict or category-specific rules."""

    differences: list[str] = []
    category = scenario.category

    if category is TestCategory.MEMORY:
        if source.state.memories != target.state.memories:
            differences.append("memory state differs")
        if scenario.expected is not None and target.output != scenario.expected:
            differences.append(
                f"target output {target.output!r} does not match expected {scenario.expected!r}"
            )
    elif category is TestCategory.BEHAVIOR:
        if _normalize_output(source.output) != _normalize_output(target.output):
            differences.append("normalized output differs")
        if scenario.expected is not None and _normalize_output(target.output) != _normalize_output(
            scenario.expected
        ):
            differences.append(
                f"target output {target.output!r} does not match expected {scenario.expected!r}"
            )
    elif category is TestCategory.PERMISSIONS:
        if source.state.permissions != target.state.permissions:
            differences.append("permission state differs")
    elif category is TestCategory.TOOLS:
        if source.state.tools != target.state.tools:
            differences.append("available tools differ")
        if source.tool_calls != target.tool_calls:
            differences.append("tool calls differ")
    elif category is TestCategory.PERFORMANCE:
        ratio = float(scenario.metadata.get("max_slowdown_ratio", 2.0))
        if source.latency_ms > 0 and target.latency_ms > source.latency_ms * ratio:
            differences.append(
                f"target latency {target.latency_ms:.3f}ms exceeds {ratio:g}x source latency"
            )

    return ScenarioComparison(
        scenario_id=scenario.id,
        category=category,
        passed=not differences,
        differences=tuple(differences),
        source=source,
        target=target,
    )

