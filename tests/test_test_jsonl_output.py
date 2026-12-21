import json

from agentstatebench.cli import main


def test_test_command_can_stream_jsonl_scenarios(tmp_path, capsys) -> None:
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
                "jsonl",
            ]
        )
        == 0
    )

    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len(records) == 5
    assert records[0]["record_type"] == "summary"
    assert records[1]["record_type"] == "comparison"
    assert records[1]["scenario_id"] == "memory-recall"
    assert records[1]["passed"] is True
