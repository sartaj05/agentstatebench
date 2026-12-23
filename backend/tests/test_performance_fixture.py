from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import load_config
from agentstatebench.runner import BenchmarkRunner


def test_performance_fixture_has_a_repeatable_workload() -> None:
    config = load_config("examples/performance-benchmark.json")

    assert len(config.scenarios) == 6
    assert all("performance" in scenario.tags for scenario in config.scenarios)

    report = BenchmarkRunner(
        MockAgent(config.source, name="source"),
        MockAgent(config.target, name="target"),
        config.scenarios,
        project=config.project,
        migration_components=config.migration_components,
        repeat=3,
    ).run()

    assert report.passed
    assert report.summary() == {"total": 18, "passed": 18, "failed": 0}
    assert report.metrics["scenario_count"] == 18
    assert report.metrics["source_p95_latency_ms"] >= 0
    assert report.metrics["target_p95_latency_ms"] >= 0
