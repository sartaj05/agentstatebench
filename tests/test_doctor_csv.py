import csv
import io

from agentstatebench.cli import main


def test_doctor_can_render_csv(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()

    assert main(["doctor", str(config_path), "--format", "csv"]) == 0
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert {row["adapter"] for row in rows} == {"source", "target"}
    assert all(len(row["fingerprint"]) == 64 for row in rows)
