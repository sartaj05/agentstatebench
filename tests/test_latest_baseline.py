import json

from agentstatebench.cli import main


def test_report_can_compare_against_latest_history_entry(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "current.json"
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

    assert (
        main(
            [
                "report",
                str(report_path),
                "--baseline",
                "latest",
                "--baseline-history",
                str(history_path),
                "--format",
                "json",
            ]
        )
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert report["baseline_comparison"]["passed"] is True
