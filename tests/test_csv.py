import csv
import io

from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.reporting.csv import render_csv, write_csv_report
from agentstatebench.runner import BenchmarkRunner


def _report():
    config = default_config()
    scenarios = tuple(Scenario.from_dict(item) for item in config["scenarios"])
    return BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        scenarios,
    ).run()


def test_csv_report_has_one_row_per_scenario(tmp_path) -> None:
    report = _report()
    path = write_csv_report(report, tmp_path / "report.csv")
    rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))

    assert len(rows) == 4
    assert rows[0]["scenario_id"] == "memory-recall"
    assert rows[0]["passed"] == "True"
    assert rows[0]["run_id"] == report.run_id
    assert render_csv(report.to_dict()).count("\n") == 5

