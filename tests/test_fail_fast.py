import json

from agentstatebench.cli import main


def test_fail_fast_stops_after_first_failed_comparison(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["scenarios"][0]["expected"] = "wrong"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    capsys.readouterr()

    assert (
        main(
            [
                "test",
                str(config_path),
                "--output",
                str(report_path),
                "--fail-fast",
                "--quiet",
            ]
        )
        == 1
    )
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["summary"] == {"total": 1, "passed": 0, "failed": 1}
