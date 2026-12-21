import json

from agentstatebench.cli import main


def test_history_can_filter_by_run_id(tmp_path, capsys) -> None:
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
    run_id = json.loads(report_path.read_text(encoding="utf-8"))["run_id"]
    capsys.readouterr()

    assert main(["history", str(history_path), "--run-id", run_id, "--format", "json"]) == 0
    entries = json.loads(capsys.readouterr().out)
    assert len(entries) == 1
    assert entries[0]["run_id"] == run_id
