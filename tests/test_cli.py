import json
from pathlib import Path

from agentstatebench.cli import main


def test_cli_runs_demo_and_writes_report(tmp_path, capsys) -> None:
    config_path = tmp_path / "agentstatebench.json"
    report_path = tmp_path / "reports" / "benchmark.json"

    assert main(["init", str(config_path)]) == 0
    assert main(["config", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(report_path)]) == 0
    assert main(["report", str(report_path)]) == 0

    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["status"] == "passed"
    assert "Status: PASSED" in capsys.readouterr().out


def test_cli_demo_runs_strict_gate_and_renders_html(tmp_path, capsys) -> None:
    config_path = Path(__file__).parents[1] / "examples" / "local-benchmark.json"
    report_path = tmp_path / "demo.json"
    html_path = tmp_path / "demo.html"

    assert (
        main(
            [
                "demo",
                str(config_path),
                "--output",
                str(report_path),
                "--html-output",
                str(html_path),
            ]
        )
        == 0
    )

    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["status"] == "passed"
    assert html_path.read_text(encoding="utf-8").startswith("<!doctype html>")
    output = capsys.readouterr().out
    assert "Valid report:" in output
    assert "Demo complete." in output


def test_cli_can_run_one_category(tmp_path) -> None:
    config_path = tmp_path / "agentstatebench.json"
    report_path = tmp_path / "filtered.json"

    assert main(["init", str(config_path)]) == 0
    assert (
        main(
            [
                "test",
                str(config_path),
                "--category",
                "memory",
                "--output",
                str(report_path),
            ]
        )
        == 0
    )

    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert [item["scenario_id"] for item in report["comparisons"]] == ["memory-recall"]


def test_cli_can_archive_and_list_history(tmp_path, capsys) -> None:
    config_path = tmp_path / "agentstatebench.json"
    report_path = tmp_path / "report.json"
    history_path = tmp_path / "history"

    assert main(["init", str(config_path)]) == 0
    assert (
        main(
            [
                "test",
                str(config_path),
                "--output",
                str(report_path),
                "--history",
                str(history_path),
            ]
        )
        == 0
    )
    assert main(["history", str(history_path)]) == 0

    assert len(list(history_path.glob("*.json"))) == 1
    assert "PASSED" in capsys.readouterr().out


def test_cli_doctor_validates_configured_adapters(tmp_path, capsys) -> None:
    config_path = tmp_path / "agentstatebench.json"
    assert main(["init", str(config_path)]) == 0

    assert main(["doctor", str(config_path)]) == 0

    output = capsys.readouterr().out
    assert "Registered adapters:" in output
    assert "mock" in output
    assert "openai" in output
    assert "source: source" in output


def test_cli_doctor_can_render_json(tmp_path, capsys) -> None:
    config_path = tmp_path / "agentstatebench.json"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()

    assert main(["doctor", str(config_path), "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)

    assert {"mock", "openai"}.issubset(data["registered_adapters"])
    assert data["adapters"]["source"]["name"] == "source"
    assert len(data["adapters"]["source"]["fingerprint"]) == 64


def test_cli_config_can_render_safe_json_metadata(tmp_path, capsys) -> None:
    config_path = tmp_path / "agentstatebench.json"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()

    assert main(["config", str(config_path), "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)

    assert data["schema_version"] == "1.0"
    assert data["source_type"] == "mock"
    assert data["scenarios"][0]["id"] == "memory-recall"
    assert "favorite_color" not in json.dumps(data)

