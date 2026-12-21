import json

from agentstatebench.cli import main


def test_test_command_repeats_selected_scenarios(tmp_path) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0

    assert (
        main(
            [
                "test",
                str(config_path),
                "--scenario",
                "memory-recall",
                "--repeat",
                "3",
                "--output",
                str(report_path),
            ]
        )
        == 0
    )

    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["summary"] == {"total": 3, "passed": 3, "failed": 0}
    assert [item["scenario_id"] for item in report["comparisons"]] == [
        "memory-recall",
        "memory-recall",
        "memory-recall",
    ]
    assert [item["iteration"] for item in report["comparisons"]] == [1, 2, 3]
