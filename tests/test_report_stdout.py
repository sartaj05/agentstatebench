import json

from agentstatebench.cli import main


def test_report_can_stream_json_to_stdout(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(report_path)]) == 0
    capsys.readouterr()

    assert main(["report", str(report_path), "--format", "json", "--output", "-"]) == 0
    rendered = json.loads(capsys.readouterr().out)
    assert rendered["status"] == "passed"


def test_report_can_stream_csv_to_stdout(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(report_path)]) == 0
    capsys.readouterr()

    assert main(["report", str(report_path), "--format", "csv", "--output", "-"]) == 0
    assert "scenario_id" in capsys.readouterr().out
