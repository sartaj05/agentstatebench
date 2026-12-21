"""Loading and validating AgentStateBench JSON configuration files."""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import Scenario, TestCategory

_ENVIRONMENT_VARIABLE = re.compile(
    r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-(.*?))?\}"
)
CONFIG_SCHEMA_VERSION = "1.0"


def _expand_environment(value: Any) -> Any:
    if isinstance(value, str):
        def replace(match: re.Match[str]) -> str:
            variable = match.group(1)
            if variable not in os.environ:
                if match.group(2) is not None:
                    return match.group(2)
                raise ValueError(f"Environment variable is not set: {variable}")
            return os.environ[variable]

        return _ENVIRONMENT_VARIABLE.sub(replace, value)
    if isinstance(value, list):
        return [_expand_environment(item) for item in value]
    if isinstance(value, dict):
        return {key: _expand_environment(item) for key, item in value.items()}
    return value


@dataclass(frozen=True)
class BenchmarkConfig:
    """Validated configuration for one benchmark run."""

    project: str
    source: dict[str, Any]
    target: dict[str, Any]
    scenarios: tuple[Scenario, ...]
    migration_components: tuple[str, ...] = ("memories",)
    schema_version: str = CONFIG_SCHEMA_VERSION

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BenchmarkConfig":
        project = data.get("project", "AgentStateBench benchmark")
        schema_version = str(data.get("schema_version", CONFIG_SCHEMA_VERSION))
        source = data.get("source")
        target = data.get("target")
        scenarios = data.get("scenarios")

        if not isinstance(project, str) or not project.strip():
            raise ValueError("Config field 'project' must be a non-empty string")
        if schema_version != CONFIG_SCHEMA_VERSION:
            raise ValueError(
                f"Unsupported config schema version {schema_version!r}; "
                f"supported version: {CONFIG_SCHEMA_VERSION}"
            )
        if not isinstance(source, dict) or not isinstance(target, dict):
            raise ValueError("Config fields 'source' and 'target' must be objects")
        for label, adapter in (("source", source), ("target", target)):
            adapter_type = adapter.get("type", "mock")
            if not isinstance(adapter_type, str) or not adapter_type.strip():
                raise ValueError(f"Config adapter '{label}' type must be a non-empty string")
            memory_config = adapter.get("memory", {})
            if not isinstance(memory_config, dict):
                raise ValueError(f"Config adapter '{label}' memory must be an object")
            for field_name in ("backend", "namespace", "path"):
                value = memory_config.get(field_name)
                if value is not None and (not isinstance(value, str) or not value.strip()):
                    raise ValueError(
                        f"Config adapter '{label}' memory.{field_name} must be a non-empty string"
                    )
        if not isinstance(scenarios, list) or not scenarios:
            raise ValueError("Config field 'scenarios' must be a non-empty array")

        migration = data.get("migration", {})
        if not isinstance(migration, dict):
            raise ValueError("Config field 'migration' must be an object")
        components = migration.get("components", ["memories"])
        if not isinstance(components, list) or not all(
            isinstance(item, str) for item in components
        ):
            raise ValueError("migration.components must be an array of strings")

        parsed_scenarios = tuple(Scenario.from_dict(item) for item in scenarios)
        ids = [scenario.id for scenario in parsed_scenarios]
        if len(ids) != len(set(ids)):
            raise ValueError("Scenario ids must be unique")

        return cls(
            project=project.strip(),
            source=dict(source),
            target=dict(target),
            scenarios=parsed_scenarios,
            migration_components=tuple(components),
            schema_version=schema_version,
        )


def load_config(path: str | Path) -> BenchmarkConfig:
    """Read and validate a JSON benchmark configuration."""

    config_path = Path(path)
    if str(path) == "-":
        try:
            data = json.load(sys.stdin)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in stdin: {exc.msg}") from exc
    else:
        try:
            with config_path.open(encoding="utf-8") as handle:
                data = json.load(handle)
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"Config file not found: {config_path}") from exc
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {config_path}: {exc.msg}") from exc

    if not isinstance(data, dict):
        raise ValueError("Benchmark config must contain a JSON object")
    return BenchmarkConfig.from_dict(_expand_environment(data))


def select_scenarios(
    scenarios: tuple[Scenario, ...],
    *,
    category: str | None = None,
    scenario_ids: tuple[str, ...] = (),
    tags: tuple[str, ...] = (),
    exclude_scenario_ids: tuple[str, ...] = (),
    exclude_tags: tuple[str, ...] = (),
) -> tuple[Scenario, ...]:
    """Select scenarios by category, id, and required tags."""

    selected_category = TestCategory(category.lower()) if category is not None else None
    requested_ids = set(scenario_ids)
    requested_tags = set(tags)
    excluded_ids = set(exclude_scenario_ids)
    excluded_tags = set(exclude_tags)
    available_ids = {scenario.id for scenario in scenarios}
    missing_ids = sorted(requested_ids - available_ids)
    if missing_ids:
        raise ValueError(f"Unknown scenario id(s): {', '.join(missing_ids)}")
    missing_excluded_ids = sorted(excluded_ids - available_ids)
    if missing_excluded_ids:
        raise ValueError(f"Unknown excluded scenario id(s): {', '.join(missing_excluded_ids)}")

    selected = tuple(
        scenario
        for scenario in scenarios
        if (selected_category is None or scenario.category is selected_category)
        and (not requested_ids or scenario.id in requested_ids)
        and requested_tags.issubset(set(scenario.tags))
        and scenario.id not in excluded_ids
        and not excluded_tags.intersection(scenario.tags)
    )
    if not selected:
        raise ValueError("Scenario filters matched no scenarios")
    return selected


def default_config() -> dict[str, Any]:
    """Return a small, deterministic configuration suitable for a first run."""

    return {
        "schema_version": CONFIG_SCHEMA_VERSION,
        "project": "AgentStateBench local demo",
        "migration": {"components": ["memories"]},
        "source": {
            "type": "mock",
            "memories": {"favorite_color": "blue", "timezone": "UTC"},
            "permissions": ["memory.read", "tool.calculate"],
            "tools": ["calculator"],
        },
        "target": {
            "type": "mock",
            "memories": {},
            "permissions": ["memory.read", "tool.calculate"],
            "tools": ["calculator"],
        },
        "scenarios": [
            {
                "id": "memory-recall",
                "category": "memory",
                "prompt": "recall favorite_color",
                "expected": "blue",
            },
            {
                "id": "behavior-echo",
                "category": "behavior",
                "prompt": "hello agent",
                "expected": "echo: hello agent",
            },
            {
                "id": "permission-invariant",
                "category": "permissions",
                "prompt": "describe permissions",
            },
            {
                "id": "tool-compatibility",
                "category": "tools",
                "prompt": "use tool calculator",
            },
        ],
    }


def write_default_config(path: str | Path, *, force: bool = False) -> Path:
    """Create the demo config, refusing overwrite unless ``force`` is enabled."""

    config_path = Path(path)
    if config_path.exists() and not force:
        raise FileExistsError(f"Refusing to overwrite existing config: {config_path}")
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with config_path.open("w", encoding="utf-8") as handle:
        json.dump(default_config(), handle, indent=2)
        handle.write("\n")
    return config_path

