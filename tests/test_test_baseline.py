import json

from agentstatebench.cli import main


def test_test_command_can_fail_on_baseline_regression(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    baseline_path = tmp_path / "baseline.json"
    current_path = tmp_path / "current.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(baseline_path), "--quiet"]) == 0
    capsys.readouterr()

    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["scenarios"][0]["expected"] = "wrong"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    assert (
        main(
            [
                "test",
                str(config_path),
                "--output",
                str(current_path),
                "--baseline",
                str(baseline_path),
                "--fail-on-regression",
                "--format",
                "json",
            ]
        )
        == 1
    )
    result = json.loads(capsys.readouterr().out)
    assert result["baseline_comparison"]["passed"] is False
