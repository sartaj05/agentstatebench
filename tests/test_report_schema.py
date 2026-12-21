from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.runner import BenchmarkRunner


def test_report_includes_schema_version_and_adapter_names() -> None:
    config = default_config()
    scenarios = tuple(Scenario.from_dict(item) for item in config["scenarios"])
    report = BenchmarkRunner(
        MockAgent(config["source"], name="source-mock"),
        MockAgent(config["target"], name="target-mock"),
        scenarios,
    ).run()

    data = report.to_dict()

    assert data["schema_version"] == "1.0"
    assert data["adapters"] == {"source": "source-mock", "target": "target-mock"}
    assert data["pass_rate"] == 1.0

