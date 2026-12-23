import json

from agentstatebench.cli import main


def test_test_command_can_render_json_to_stdout(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()

    assert (
        main(
            [
                "test",
                str(config_path),
                "--output",
                str(report_path),
                "--format",
                "json",
            ]
        )
        == 0
    )

    rendered = json.loads(capsys.readouterr().out)
    assert rendered["status"] == "passed"
    assert rendered["summary"]["total"] == 4
