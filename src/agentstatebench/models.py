"""Core domain models shared by adapters, runners, and reporters."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4

from .redaction import redact_memories, redact_text


class TestCategory(StrEnum):
    """Categories of stateful-agent compatibility checks."""

    __test__ = False

    MEMORY = "memory"
    BEHAVIOR = "behavior"
    PERMISSIONS = "permissions"
    TOOLS = "tools"
    PERFORMANCE = "performance"


class IssueSeverity(StrEnum):
    """Severity attached to a comparison issue."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class StateSnapshot:
    """Portable state exposed by an agent adapter."""

    memories: dict[str, str] = field(default_factory=dict)
    permissions: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()

    def _content_dict(self, *, redact_memory_keys: Iterable[str] = ()) -> dict[str, Any]:
        memories = redact_memories(self.memories, redact_memory_keys)
        return {
            "memories": memories,
            "permissions": list(self.permissions),
            "tools": list(self.tools),
        }

    def fingerprint(self, *, redact_memory_keys: Iterable[str] = ()) -> str:
        """Return a deterministic SHA-256 fingerprint of the snapshot contents."""

        payload = json.dumps(
            self._content_dict(redact_memory_keys=redact_memory_keys),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    def to_dict(self, *, redact_memory_keys: Iterable[str] = ()) -> dict[str, Any]:
        data = self._content_dict(redact_memory_keys=redact_memory_keys)
        data["fingerprint"] = self.fingerprint(redact_memory_keys=redact_memory_keys)
        return data

    def diff(self, other: "StateSnapshot") -> dict[str, Any]:
        """Return structured changes needed to move this snapshot to ``other``."""

        memory_keys = set(self.memories) & set(other.memories)
        changed_memories = {
            key: {"before": self.memories.get(key), "after": other.memories.get(key)}
            for key in sorted(memory_keys)
            if self.memories.get(key) != other.memories.get(key)
        }

        def set_diff(before: tuple[str, ...], after: tuple[str, ...]) -> dict[str, list[str]]:
            before_set = set(before)
            after_set = set(after)
            return {
                "added": sorted(after_set - before_set),
                "removed": sorted(before_set - after_set),
            }

        return {
            "memories": {
                "changed": changed_memories,
                "added": sorted(set(other.memories) - set(self.memories)),
                "removed": sorted(set(self.memories) - set(other.memories)),
            },
            "permissions": set_diff(self.permissions, other.permissions),
            "tools": set_diff(self.tools, other.tools),
        }


@dataclass(frozen=True)
class Scenario:
    """One prompt and the comparison rule used to evaluate it."""

    id: str
    category: TestCategory
    prompt: str
    description: str | None = None
    expected: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    tags: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Scenario":
        try:
            scenario_id = str(data["id"])
            category = TestCategory(str(data["category"]).lower())
            prompt = str(data["prompt"])
        except KeyError as exc:
            raise ValueError(f"Scenario is missing required field: {exc.args[0]}") from exc
        except ValueError as exc:
            raise ValueError(f"Invalid scenario category: {data.get('category')!r}") from exc

        expected = data.get("expected")
        if expected is not None:
            expected = str(expected)

        description = data.get("description")
        if description is not None:
            description = str(description)

        metadata = data.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ValueError(f"Scenario {scenario_id!r} metadata must be an object")
        matcher = metadata.get("matcher")
        if matcher is not None and str(matcher).lower() not in {
            "exact",
            "contains",
            "regex",
            "json",
        }:
            raise ValueError(
                f"Scenario {scenario_id!r} has unsupported matcher {matcher!r}; "
                "available matchers: exact, contains, regex, json"
            )
        retries = metadata.get("retries")
        if retries is not None and (
            isinstance(retries, bool) or not isinstance(retries, int) or retries < 0
        ):
            raise ValueError(f"Scenario {scenario_id!r} retries must be a non-negative integer")
        retry_delay_ms = metadata.get("retry_delay_ms")
        if retry_delay_ms is not None and (
            isinstance(retry_delay_ms, bool)
            or not isinstance(retry_delay_ms, (int, float))
            or retry_delay_ms < 0
        ):
            raise ValueError(f"Scenario {scenario_id!r} retry_delay_ms must be non-negative")
        for field_name in (
            "required_permissions",
            "forbidden_permissions",
            "expected_permissions",
            "required_tools",
            "forbidden_tools",
            "expected_tools",
            "required_tool_calls",
            "forbidden_tool_calls",
            "expected_tool_calls",
        ):
            value = metadata.get(field_name)
            if value is not None and (
                not isinstance(value, list) or not all(isinstance(item, str) for item in value)
            ):
                raise ValueError(
                    f"Scenario {scenario_id!r} {field_name} must be an array of strings"
                )
        for field_name in ("max_slowdown_ratio", "max_latency_ms", "max_token_count"):
            value = metadata.get(field_name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0
            ):
                raise ValueError(f"Scenario {scenario_id!r} {field_name} must be non-negative")

        tags = data.get("tags", [])
        if not isinstance(tags, list) or not all(isinstance(item, str) for item in tags):
            raise ValueError(f"Scenario {scenario_id!r} tags must be an array of strings")

        return cls(
            id=scenario_id,
            category=category,
            prompt=prompt,
            description=description,
            expected=expected,
            metadata=dict(metadata),
            tags=tuple(dict.fromkeys(item.strip() for item in tags if item.strip())),
        )


@dataclass(frozen=True)
class AgentObservation:
    """Output and state observed after running a scenario."""

    output: str
    state: StateSnapshot
    tool_calls: tuple[str, ...] = ()
    latency_ms: float = 0.0
    token_count: int | None = None
    error: str | None = None
    attempts: int = 1

    def to_dict(self, *, redact_memory_keys: Iterable[str] = ()) -> dict[str, Any]:
        output = redact_text(self.output, self.state.memories, redact_memory_keys)
        error = (
            redact_text(self.error, self.state.memories, redact_memory_keys)
            if self.error is not None
            else None
        )
        return {
            "output": output,
            "state": self.state.to_dict(redact_memory_keys=redact_memory_keys),
            "tool_calls": list(self.tool_calls),
            "latency_ms": round(self.latency_ms, 3),
            "token_count": self.token_count,
            "error": error,
            "attempts": self.attempts,
        }


@dataclass(frozen=True)
class ScenarioComparison:
    """Result of comparing source and target observations."""

    scenario_id: str
    category: TestCategory
    passed: bool
    differences: tuple[str, ...]
    source: AgentObservation
    target: AgentObservation
    tags: tuple[str, ...] = ()
    issues: tuple["ComparisonIssue", ...] = ()
    description: str | None = None
    iteration: int = 1

    def to_dict(self, *, redact_memory_keys: Iterable[str] = ()) -> dict[str, Any]:
        memories = dict(self.source.state.memories)
        memories.update(self.target.state.memories)
        return {
            "scenario_id": self.scenario_id,
            "description": self.description,
            "iteration": self.iteration,
            "category": self.category.value,
            "passed": self.passed,
            "differences": [
                redact_text(difference, memories, redact_memory_keys)
                for difference in self.differences
            ],
            "tags": list(self.tags),
            "issues": [
                issue.to_dict(redact_memories=memories, redact_memory_keys=redact_memory_keys)
                for issue in self.issues
            ],
            "source": self.source.to_dict(redact_memory_keys=redact_memory_keys),
            "target": self.target.to_dict(redact_memory_keys=redact_memory_keys),
        }


@dataclass(frozen=True)
class ComparisonIssue:
    """Machine-readable explanation for one comparison difference."""

    code: str
    message: str
    severity: IssueSeverity = IssueSeverity.ERROR

    def to_dict(
        self,
        *,
        redact_memories: dict[str, str] | None = None,
        redact_memory_keys: Iterable[str] = (),
    ) -> dict[str, str]:
        message = self.message
        if redact_memories is not None:
            message = redact_text(message, redact_memories, redact_memory_keys)
        return {
            "code": self.code,
            "message": message,
            "severity": self.severity.value,
        }


@dataclass(frozen=True)
class BenchmarkReport:
    """Complete, serializable result of a benchmark run."""

    project: str
    started_at: str
    finished_at: str
    migration_components: tuple[str, ...]
    comparisons: tuple[ScenarioComparison, ...]
    run_id: str = field(default_factory=lambda: uuid4().hex)
    schema_version: str = "1.0"
    source_adapter: str = "source"
    target_adapter: str = "target"
    metrics: dict[str, float | int] = field(default_factory=dict)
    migration: dict[str, Any] = field(default_factory=dict)
    migration_error: str | None = None

    @classmethod
    def start_timestamp(cls) -> str:
        return datetime.now(timezone.utc).isoformat()

    @property
    def passed(self) -> bool:
        return self.migration_error is None and all(
            comparison.passed for comparison in self.comparisons
        )

    @property
    def status(self) -> str:
        return "passed" if self.passed else "failed"

    @property
    def pass_rate(self) -> float:
        total = len(self.comparisons)
        return 1.0 if total == 0 else self.summary()["passed"] / total

    @property
    def duration_ms(self) -> float:
        """Return elapsed wall-clock time when report timestamps are parseable."""

        try:
            started = datetime.fromisoformat(self.started_at.replace("Z", "+00:00"))
            finished = datetime.fromisoformat(self.finished_at.replace("Z", "+00:00"))
        except ValueError:
            return 0.0
        return round(max((finished - started).total_seconds() * 1000, 0.0), 3)

    def summary(self) -> dict[str, int]:
        total = len(self.comparisons)
        passed = sum(comparison.passed for comparison in self.comparisons)
        return {"total": total, "passed": passed, "failed": total - passed}

    def category_summary(self) -> dict[str, dict[str, int]]:
        categories: dict[str, dict[str, int]] = {}
        for comparison in self.comparisons:
            category = comparison.category.value
            summary = categories.setdefault(category, {"total": 0, "passed": 0, "failed": 0})
            summary["total"] += 1
            summary["passed" if comparison.passed else "failed"] += 1
        return categories

    def issue_summary(self) -> dict[str, Any]:
        by_severity = {severity.value: 0 for severity in IssueSeverity}
        total = 0
        for comparison in self.comparisons:
            for issue in comparison.issues:
                by_severity[issue.severity.value] += 1
                total += 1
        return {"total": total, "by_severity": by_severity}

    def to_dict(self, *, redact_memory_keys: Iterable[str] = ()) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "schema_version": self.schema_version,
            "project": self.project,
            "status": self.status,
            "adapters": {
                "source": self.source_adapter,
                "target": self.target_adapter,
            },
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_ms": self.duration_ms,
            "migration_components": list(self.migration_components),
            "migration": dict(self.migration),
            "migration_error": self.migration_error,
            "summary": self.summary(),
            "pass_rate": round(self.pass_rate, 3),
            "categories": self.category_summary(),
            "issues": self.issue_summary(),
            "metrics": dict(self.metrics),
            "comparisons": [
                comparison.to_dict(redact_memory_keys=redact_memory_keys)
                for comparison in self.comparisons
            ],
        }

