import json

from agentstatebench.cli import main


def test_test_command_can_use_latest_history_baseline(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    baseline_path = tmp_path / "baseline.json"
    current_path = tmp_path / "current.json"
    history_path = tmp_path / "history"
    assert main(["init", str(config_path)]) == 0
    assert (
        main(
            [
                "test",
                str(config_path),
                "--output",
                str(baseline_path),
                "--history",
                str(history_path),
                "--quiet",
            ]
        )
        == 0
    )
    capsys.readouterr()

    assert (
        main(
            [
                "test",
                str(config_path),
                "--output",
                str(current_path),
                "--baseline",
                "latest",
                "--baseline-history",
                str(history_path),
                "--fail-on-regression",
                "--format",
                "json",
            ]
        )
        == 0
    )
    result = json.loads(capsys.readouterr().out)
    assert result["baseline_comparison"]["passed"] is True
