import json

from agentstatebench.cli import main


def test_report_sort_orders_scenarios_deterministically(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(report_path), "--quiet"]) == 0
    capsys.readouterr()

    assert main(["report", str(report_path), "--sort", "scenario", "--format", "json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert [item["scenario_id"] for item in report["comparisons"]] == [
        "behavior-echo",
        "memory-recall",
        "permission-invariant",
        "tool-compatibility",
    ]
