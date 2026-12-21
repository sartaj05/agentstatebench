import json

from agentstatebench.cli import main


def test_report_limit_recalculates_summary(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(report_path), "--quiet"]) == 0
    capsys.readouterr()

    assert main(["report", str(report_path), "--limit", "2", "--format", "json"]) == 0
    filtered = json.loads(capsys.readouterr().out)
    assert filtered["summary"] == {"total": 2, "passed": 2, "failed": 0}
    assert len(filtered["comparisons"]) == 2
