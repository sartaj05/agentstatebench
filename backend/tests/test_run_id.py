from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.runner import BenchmarkRunner


def test_each_benchmark_report_has_a_unique_run_id() -> None:
    config = default_config()
    scenarios = (Scenario.from_dict(config["scenarios"][0]),)

    first = BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        scenarios,
    ).run()
    second = BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        scenarios,
    ).run()

    assert first.run_id
    assert first.run_id != second.run_id
    assert first.to_dict()["run_id"] == first.run_id
