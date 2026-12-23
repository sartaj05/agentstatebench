import json

from agentstatebench.cli import main
from agentstatebench.reporting.history import summarize_trends


def test_summarize_trends_tracks_pass_rate_and_latency() -> None:
    reports = [
        {
            "pass_rate": 0.5,
            "metrics": {"source_p95_latency_ms": 10, "target_p95_latency_ms": 12},
        },
        {
            "pass_rate": 0.75,
            "metrics": {"source_p95_latency_ms": 20, "target_p95_latency_ms": 22},
        },
        {
            "pass_rate": 1.0,
            "metrics": {"source_p95_latency_ms": 15, "target_p95_latency_ms": 18},
        },
    ]

    trends = summarize_trends(reports)

    assert trends["runs"] == 3
    assert trends["pass_rate"] == {
        "count": 3,
        "first": 0.5,
        "latest": 1.0,
        "change": 0.5,
        "minimum": 0.5,
        "maximum": 1.0,
    }
    assert trends["latency_ms"]["target_p95"] == {
        "count": 3,
        "first": 12.0,
        "latest": 18.0,
        "change": 6.0,
        "minimum": 12.0,
        "maximum": 22.0,
    }


def test_history_command_can_render_trends_as_json(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    history_path = tmp_path / "history"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()

    for _ in range(2):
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

    assert main(["history", str(history_path), "--trends", "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)

    assert len(payload["entries"]) == 2
    assert payload["trends"]["runs"] == 2
    assert payload["trends"]["pass_rate"]["latest"] == 1.0
    assert payload["trends"]["latency_ms"]["target_p95"]["latest"] > 0
