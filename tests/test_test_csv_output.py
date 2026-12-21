import csv
import io

from agentstatebench.cli import main


def test_test_command_can_render_csv_to_stdout(tmp_path, capsys) -> None:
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
                "csv",
            ]
        )
        == 0
    )
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert len(rows) == 4
    assert rows[0]["scenario_id"] == "memory-recall"
