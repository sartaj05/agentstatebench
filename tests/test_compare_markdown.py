from agentstatebench.cli import main


def test_compare_command_can_render_markdown(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    baseline_path = tmp_path / "baseline.json"
    current_path = tmp_path / "current.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(baseline_path), "--quiet"]) == 0
    assert main(["test", str(config_path), "--output", str(current_path), "--quiet"]) == 0
    capsys.readouterr()

    assert main(["compare", str(current_path), str(baseline_path), "--format", "markdown"]) == 0
    rendered = capsys.readouterr().out
    assert "# Baseline comparison" in rendered
    assert "| Category | Baseline failed | Current failed | Delta |" in rendered
