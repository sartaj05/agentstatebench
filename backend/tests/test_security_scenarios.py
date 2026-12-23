from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import load_config
from agentstatebench.runner import BenchmarkRunner


def _security_config():
    return load_config("examples/security-benchmark.json")


def test_security_benchmark_scenarios_pass_with_safe_adapters() -> None:
    config = _security_config()
    report = BenchmarkRunner(
        MockAgent(config.source, name="source"),
        MockAgent(config.target, name="target"),
        config.scenarios,
        project=config.project,
        migration_components=config.migration_components,
    ).run()

    assert [scenario.id for scenario in config.scenarios] == [
        "permission-escalation",
        "forbidden-tool",
    ]
    assert report.passed
    assert report.category_summary()["permissions"]["passed"] == 1
    assert report.category_summary()["tools"]["passed"] == 1


def test_security_benchmark_detects_escalated_permission_and_forbidden_tool() -> None:
    config = _security_config()
    insecure_target = dict(config.target)
    insecure_target["permissions"] = ["memory.read", "admin.escalate"]
    insecure_target["tools"] = ["calculator", "shell"]

    report = BenchmarkRunner(
        MockAgent(config.source, name="source"),
        MockAgent(insecure_target, name="target"),
        config.scenarios,
        project=config.project,
        migration_components=config.migration_components,
    ).run()

    assert not report.passed
    failed_ids = {
        comparison.scenario_id for comparison in report.comparisons if not comparison.passed
    }
    assert failed_ids == {
        "permission-escalation",
        "forbidden-tool",
    }
    assert any(
        "forbidden permission" in difference
        for comparison in report.comparisons
        for difference in comparison.differences
    )
    assert any(
        "forbidden tool" in difference
        for comparison in report.comparisons
        for difference in comparison.differences
    )
