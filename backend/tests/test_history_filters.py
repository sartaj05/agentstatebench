import json

from agentstatebench.cli import main


def test_history_can_filter_by_status_and_project(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    history_path = tmp_path / "history"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                "test",
                str(config_path),
                "--output",
                str(report_path),
                "--history",
                str(history_path),
                "--quiet",
            ]
        )
        == 0
    )

    assert (
        main(
            [
                "history",
                str(history_path),
                "--status",
                "passed",
                "--project",
                "AgentStateBench local demo",
                "--format",
                "json",
            ]
        )
        == 0
    )
    entries = json.loads(capsys.readouterr().out)
    assert len(entries) == 1
    assert entries[0]["status"] == "passed"
    assert entries[0]["run_id"]
    assert entries[0]["pass_rate"] == 1.0
