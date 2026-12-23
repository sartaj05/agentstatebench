"""Comparison rules for benchmark observations."""

from __future__ import annotations

import json
import re

from .models import (
    AgentObservation,
    ComparisonIssue,
    IssueSeverity,
    Scenario,
    ScenarioComparison,
    TestCategory,
)
from .policies import exact_sequence_violations, exact_state_violations, policy_violations


def _normalize_output(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).casefold()


def _matches_expected(output: str, expected: str, matcher: str) -> bool:
    normalized_output = _normalize_output(output)
    normalized_expected = _normalize_output(expected)
    if matcher == "exact":
        return normalized_output == normalized_expected
    if matcher == "contains":
        return normalized_expected in normalized_output
    if matcher == "regex":
        return re.search(expected, output, re.IGNORECASE) is not None
    if matcher == "json":
        try:
            return json.loads(output) == json.loads(expected)
        except (json.JSONDecodeError, TypeError):
            return False
    raise ValueError(
        f"Unsupported behavior matcher {matcher!r}; available matchers: "
        "exact, contains, regex, json"
    )


def _append_set_diff(
    differences: list[str], label: str, source: set[str], target: set[str]
) -> None:
    added = sorted(target - source)
    removed = sorted(source - target)
    if added:
        differences.append(f"{label} added in target: {added!r}")
    if removed:
        differences.append(f"{label} removed from target: {removed!r}")


def _append_memory_diff(
    differences: list[str], source: dict[str, str], target: dict[str, str]
) -> None:
    added = sorted(set(target) - set(source))
    removed = sorted(set(source) - set(target))
    changed = sorted(key for key in set(source) & set(target) if source[key] != target[key])
    if added:
        differences.append(f"memory keys added in target: {added!r}")
    if removed:
        differences.append(f"memory keys removed from target: {removed!r}")
    if changed:
        differences.append(f"memory values changed: {changed!r}")


def _issue_code(category: TestCategory, difference: str) -> str:
    if "execution failed" in difference:
        suffix = "execution_error"
    elif "does not match" in difference:
        suffix = "output_mismatch"
    elif "state differs" in difference or "keys " in difference or "values changed" in difference:
        suffix = "state_drift"
    elif "policy" in difference or "required" in difference or "forbidden" in difference:
        suffix = "policy_violation"
    elif "tool calls differ" in difference or "tools differ" in difference:
        suffix = "tool_drift"
    elif "latency" in difference or "token count" in difference:
        suffix = "performance_budget"
    else:
        suffix = "difference"
    return f"{category.value}.{suffix}"


def compare_observations(
    scenario: Scenario,
    source: AgentObservation,
    target: AgentObservation,
) -> ScenarioComparison:
    """Compare observations using strict or category-specific rules."""

    differences: list[str] = []
    category = scenario.category

    if source.error is not None:
        differences.append(f"source execution failed: {source.error}")
    if target.error is not None:
        differences.append(f"target execution failed: {target.error}")

    if source.error is not None or target.error is not None:
        pass
    elif category is TestCategory.MEMORY:
        if source.state.memories != target.state.memories:
            differences.append("memory state differs")
            _append_memory_diff(differences, source.state.memories, target.state.memories)
        if scenario.expected is not None and target.output != scenario.expected:
            differences.append(
                f"target output {target.output!r} does not match expected {scenario.expected!r}"
            )
        expected_memories = scenario.metadata.get("expected_memories")
        if expected_memories is not None:
            if not isinstance(expected_memories, dict) or not all(
                isinstance(key, str) for key in expected_memories
            ):
                raise ValueError("expected_memories must be an object with string keys")
            for key, expected_value in expected_memories.items():
                expected_value = str(expected_value)
                for label, observation in (("source", source), ("target", target)):
                    actual_value = observation.state.memories.get(key)
                    if actual_value != expected_value:
                        differences.append(
                            f"{label} memory {key!r} value {actual_value!r} does not match "
                            f"expected {expected_value!r}"
                        )
    elif category is TestCategory.BEHAVIOR:
        matcher = str(scenario.metadata.get("matcher", "exact")).lower()
        if scenario.expected is None:
            if _normalize_output(source.output) != _normalize_output(target.output):
                differences.append("normalized output differs")
        else:
            if not _matches_expected(source.output, scenario.expected, matcher):
                differences.append(
                    f"source output {source.output!r} does not match {matcher} expected "
                    f"{scenario.expected!r}"
                )
            if not _matches_expected(target.output, scenario.expected, matcher):
                differences.append(
                    f"target output {target.output!r} does not match {matcher} expected "
                    f"{scenario.expected!r}"
                )
    elif category is TestCategory.PERMISSIONS:
        if source.state.permissions != target.state.permissions:
            differences.append("permission state differs")
            _append_set_diff(
                differences,
                "permissions",
                set(source.state.permissions),
                set(target.state.permissions),
            )
        differences.extend(
            policy_violations(
                target.state.permissions,
                required=scenario.metadata.get("required_permissions"),
                forbidden=scenario.metadata.get("forbidden_permissions"),
                label="permissions",
            )
        )
        expected_permissions = scenario.metadata.get("expected_permissions")
        if expected_permissions is not None:
            for label, observation in (("source", source), ("target", target)):
                differences.extend(
                    f"{label} {difference}"
                    for difference in exact_state_violations(
                        observation.state.permissions,
                        expected_permissions,
                        label="permissions",
                    )
                )
    elif category is TestCategory.TOOLS:
        expected_tool_calls = scenario.metadata.get("expected_tool_calls")
        if expected_tool_calls is not None:
            for label, observation in (("source", source), ("target", target)):
                differences.extend(
                    f"{label} {difference}"
                    for difference in exact_sequence_violations(
                        observation.tool_calls,
                        expected_tool_calls,
                        label="tool_calls",
                    )
                )
        if source.state.tools != target.state.tools:
            differences.append("available tools differ")
            _append_set_diff(
                differences,
                "tools",
                set(source.state.tools),
                set(target.state.tools),
            )
        if source.tool_calls != target.tool_calls:
            differences.append("tool calls differ")
        differences.extend(
            policy_violations(
                target.state.tools,
                required=scenario.metadata.get("required_tools"),
                forbidden=scenario.metadata.get("forbidden_tools"),
                label="tools",
            )
        )
        expected_tools = scenario.metadata.get("expected_tools")
        if expected_tools is not None:
            for label, observation in (("source", source), ("target", target)):
                differences.extend(
                    f"{label} {difference}"
                    for difference in exact_state_violations(
                        observation.state.tools,
                        expected_tools,
                        label="tools",
                    )
                )
        differences.extend(
            policy_violations(
                target.tool_calls,
                required=scenario.metadata.get("required_tool_calls"),
                forbidden=scenario.metadata.get("forbidden_tool_calls"),
                label="tool_calls",
            )
        )
    elif category is TestCategory.PERFORMANCE:
        ratio = float(scenario.metadata.get("max_slowdown_ratio", 2.0))
        if source.latency_ms > 0 and target.latency_ms > source.latency_ms * ratio:
            differences.append(
                f"target latency {target.latency_ms:.3f}ms exceeds {ratio:g}x source latency"
            )
        max_latency = scenario.metadata.get("max_latency_ms")
        if max_latency is not None:
            max_latency = float(max_latency)
            if max_latency < 0:
                raise ValueError("max_latency_ms must be non-negative")
            if target.latency_ms > max_latency:
                differences.append(
                    f"target latency {target.latency_ms:.3f}ms exceeds {max_latency:g}ms budget"
                )
        max_tokens = scenario.metadata.get("max_token_count")
        if max_tokens is not None:
            max_tokens = int(max_tokens)
            if max_tokens < 0:
                raise ValueError("max_token_count must be non-negative")
            if target.token_count is not None and target.token_count > max_tokens:
                differences.append(
                    f"target token count {target.token_count} exceeds {max_tokens} budget"
                )

    return ScenarioComparison(
        scenario_id=scenario.id,
        category=category,
        passed=not differences,
        differences=tuple(differences),
        source=source,
        target=target,
        tags=scenario.tags,
        description=scenario.description,
        issues=tuple(
            ComparisonIssue(
                code=_issue_code(category, difference),
                message=difference,
                severity=(
                    IssueSeverity.WARNING
                    if category is TestCategory.BEHAVIOR
                    and str(scenario.metadata.get("matcher", "exact")).lower() != "exact"
                    else IssueSeverity.ERROR
                ),
            )
            for difference in differences
        ),
    )

