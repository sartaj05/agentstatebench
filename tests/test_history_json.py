import json

from agentstatebench.cli import main


def test_history_command_can_render_json(tmp_path, capsys) -> None:
    config_path = tmp_path / "config.json"
    report_path = tmp_path / "report.json"
    history_path = tmp_path / "history"

    assert main(["init", str(config_path)]) == 0
    assert (
        main(
            [
                "test",
                str(config_path),
                "--output",
                str(report_path),
                "--history",
                str(history_path),
            ]
        )
        == 0
    )
    capsys.readouterr()

    assert main(["history", str(history_path), "--format", "json"]) == 0
    entries = json.loads(capsys.readouterr().out)

    assert len(entries) == 1
    assert entries[0]["status"] == "passed"
    assert entries[0]["summary"]["total"] == 4

