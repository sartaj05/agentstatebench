import json

from agentstatebench.cli import main


def test_quality_command_evaluates_saved_report(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(report_path), "--quiet"]) == 0
    capsys.readouterr()

    assert (
        main(
            [
                "quality",
                str(report_path),
                "--min-pass-rate",
                "1",
                "--format",
                "json",
            ]
        )
        == 0
    )
    result = json.loads(capsys.readouterr().out)
    assert result == {
        "passed": True,
        "reasons": [],
        "thresholds": {
            "min_pass_rate": 1.0,
            "max_failures": None,
            "fail_on_warning": False,
            "category_thresholds": {},
        },
    }
