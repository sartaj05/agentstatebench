from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.runner import BenchmarkRunner


def _config_objects():
    config = default_config()
    scenarios = tuple(Scenario.from_dict(item) for item in config["scenarios"])
    return config, scenarios


def test_default_benchmark_passes_after_memory_migration() -> None:
    config, scenarios = _config_objects()
    source = MockAgent(config["source"], name="source")
    target = MockAgent(config["target"], name="target")

    report = BenchmarkRunner(
        source,
        target,
        scenarios,
        project=config["project"],
        migration_components=("memories",),
    ).run()

    assert report.passed
    assert report.summary() == {"total": 4, "passed": 4, "failed": 0}


def test_permission_drift_is_reported() -> None:
    config, scenarios = _config_objects()
    config["target"]["permissions"] = []
    source = MockAgent(config["source"], name="source")
    target = MockAgent(config["target"], name="target")

    report = BenchmarkRunner(
        source,
        target,
        scenarios,
        project=config["project"],
        migration_components=("memories",),
    ).run()

    permission_result = next(
        item for item in report.comparisons if item.scenario_id == "permission-invariant"
    )
    assert not permission_result.passed
    assert "permission state differs" in permission_result.differences

