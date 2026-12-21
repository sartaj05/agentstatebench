import json

from agentstatebench.cli import main


def test_validate_report_command_accepts_a_saved_report(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(report_path)]) == 0
    capsys.readouterr()

    assert main(["validate-report", str(report_path), "--format", "json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result == {"valid": True, "errors": []}


def test_validate_report_command_fails_for_a_corrupt_summary(tmp_path, capsys) -> None:
    report_path = tmp_path / "report.json"
    report_path.write_text(
        json.dumps(
            {
                "run_id": "run",
                "schema_version": "1.0",
                "project": "demo",
                "status": "passed",
                "comparisons": [],
                "summary": {"total": 1, "passed": 1, "failed": 0},
                "categories": {},
                "issues": {},
                "metrics": {},
            }
        ),
        encoding="utf-8",
    )

    assert main(["validate-report", str(report_path)]) == 1
    assert "summary.total" in capsys.readouterr().out
