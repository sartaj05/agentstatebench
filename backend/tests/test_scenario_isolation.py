from agentstatebench.adapters.mock import MockAgent
from agentstatebench.models import Scenario, TestCategory
from agentstatebench.runner import BenchmarkRunner


def test_isolated_scenarios_do_not_leak_memory_mutations() -> None:
    scenarios = (
        Scenario(
            id="remember",
            category=TestCategory.MEMORY,
            prompt="remember temporary=value",
        ),
        Scenario(
            id="recall",
            category=TestCategory.MEMORY,
            prompt="recall temporary",
            expected="not found",
        ),
    )

    report = BenchmarkRunner(
        MockAgent({"memories": {}, "permissions": [], "tools": []}, name="source"),
        MockAgent({"memories": {}, "permissions": [], "tools": []}, name="target"),
        scenarios,
        isolate_scenarios=True,
    ).run()

    assert report.passed
    assert report.summary() == {"total": 2, "passed": 2, "failed": 0}
