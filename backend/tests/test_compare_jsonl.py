import json

from agentstatebench.cli import main


def test_compare_command_can_render_jsonl(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    baseline_path = tmp_path / "baseline.json"
    current_path = tmp_path / "current.json"
    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(baseline_path), "--quiet"]) == 0
    assert main(["test", str(config_path), "--output", str(current_path), "--quiet"]) == 0
    capsys.readouterr()

    assert main(["compare", str(current_path), str(baseline_path), "--format", "jsonl"]) == 0
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert records[0]["record_type"] == "summary"
    assert records[0]["passed"] is True
    assert all(record["record_type"] == "category_delta" for record in records[1:])
