import csv
import io

from agentstatebench.cli import main


def test_config_can_render_scenarios_as_csv(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()

    assert main(["config", str(config_path), "--format", "csv"]) == 0
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert len(rows) == 4
    assert rows[0]["id"] == "memory-recall"
