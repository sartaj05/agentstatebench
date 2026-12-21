import json

from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.reporting.jsonl import report_records, write_jsonl_report
from agentstatebench.runner import BenchmarkRunner


def _report():
    config = default_config()
    scenarios = tuple(Scenario.from_dict(item) for item in config["scenarios"])
    return BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        scenarios,
    ).run()


def test_jsonl_report_has_summary_and_comparison_records(tmp_path) -> None:
    report = _report()
    path = write_jsonl_report(report, tmp_path / "report.jsonl")
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    assert records[0]["record_type"] == "summary"
    assert records[0]["summary"]["total"] == 4
    assert records[1]["run_id"] == report.run_id
    assert [record["record_type"] for record in records[1:]] == [
        "comparison",
        "comparison",
        "comparison",
        "comparison",
    ]
    assert len(report_records(report)) == 5

