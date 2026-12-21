import json

from agentstatebench.cli import main


def test_report_status_filter_rejects_no_matching_scenarios(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(report_path), "--quiet"]) == 0
    capsys.readouterr()

    assert main(["report", str(report_path), "--status", "failed", "--format", "json"]) == 2
    assert "matched no scenarios" in capsys.readouterr().err


def test_report_status_filter_can_render_passed_scenarios(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(report_path), "--quiet"]) == 0
    capsys.readouterr()

    assert main(["report", str(report_path), "--status", "passed", "--format", "json"]) == 0
    filtered = json.loads(capsys.readouterr().out)
    assert filtered["summary"]["total"] == 4
