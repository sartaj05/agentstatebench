import json

from agentstatebench.cli import main


def test_test_json_output_includes_quality_gate_result(tmp_path, capsys) -> None:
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
                "json",
                "--min-pass-rate",
                "1",
            ]
        )
        == 0
    )
    output = json.loads(capsys.readouterr().out)
    assert output["quality_gate"] == {
        "passed": True,
        "reasons": [],
        "category_thresholds": {},
    }
