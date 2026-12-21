import json

from agentstatebench.cli import main


def test_compare_command_returns_machine_readable_baseline_result(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    current_path = tmp_path / "current.json"
    baseline_path = tmp_path / "baseline.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(current_path)]) == 0
    current_path.replace(baseline_path)
    assert main(["test", str(config_path), "--output", str(current_path)]) == 0
    capsys.readouterr()

    assert (
        main(
            [
                "compare",
                str(current_path),
                str(baseline_path),
                "--format",
                "json",
                "--fail-on-regression",
            ]
        )
        == 0
    )
    result = json.loads(capsys.readouterr().out)
    assert result["passed"] is True
    assert result["regressions"] == []
