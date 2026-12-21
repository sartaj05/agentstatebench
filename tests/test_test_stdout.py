import json

from agentstatebench.cli import main


def test_test_command_streams_json_report_when_output_is_dash(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()

    assert main(["test", str(config_path), "--output", "-"]) == 0

    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "passed"
    assert report["summary"]["total"] == 4
