import csv
import io

from agentstatebench.cli import main


def test_history_can_render_csv(tmp_path, capsys) -> None:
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
    capsys.readouterr()

    assert main(["history", str(history_path), "--format", "csv"]) == 0
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert len(rows) == 1
    assert rows[0]["status"] == "passed"
    assert rows[0]["pass_rate"] == "1.0"
    assert rows[0]["total"] == "4"
