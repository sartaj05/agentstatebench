import json

from agentstatebench.cli import main


def test_report_can_exclude_a_scenario_id(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(report_path), "--quiet"]) == 0
    capsys.readouterr()

    assert (
        main(
            [
                "report",
                str(report_path),
                "--exclude-scenario",
                "behavior-echo",
                "--format",
                "json",
            ]
        )
        == 0
    )
    filtered = json.loads(capsys.readouterr().out)
    ids = [comparison["scenario_id"] for comparison in filtered["comparisons"]]
    assert ids == ["memory-recall", "permission-invariant", "tool-compatibility"]
