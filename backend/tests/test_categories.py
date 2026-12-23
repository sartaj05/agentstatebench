from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.runner import BenchmarkRunner


def test_report_contains_category_summaries() -> None:
    config = default_config()
    scenarios = tuple(Scenario.from_dict(item) for item in config["scenarios"])
    report = BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        scenarios,
    ).run()

    categories = report.to_dict()["categories"]

    assert categories["memory"] == {"total": 1, "passed": 1, "failed": 0}
    assert categories["behavior"]["passed"] == 1
    assert sum(item["total"] for item in categories.values()) == 4

