from agentstatebench.cli import main


def test_history_can_render_markdown(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    history_path = tmp_path / "history"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()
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

    assert main(["history", str(history_path), "--format", "markdown"]) == 0
    rendered = capsys.readouterr().out
    assert "| File | Run ID | Project | Status | Pass rate |" in rendered
    assert "| PASSED |" in rendered
