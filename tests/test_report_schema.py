import json
from importlib.resources import files
from pathlib import Path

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


def test_public_and_packaged_report_schemas_match() -> None:
    public_schema = json.loads(
        Path("schemas/report.schema.json").read_text(encoding="utf-8")
    )
    packaged_schema = json.loads(
        files("agentstatebench.schemas")
        .joinpath("report.schema.json")
        .read_text(encoding="utf-8")
    )

    assert public_schema == packaged_schema
