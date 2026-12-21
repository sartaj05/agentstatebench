import json

from agentstatebench.cli import main


def test_list_command_renders_filtered_scenarios_as_json(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()

    assert main(["list", str(config_path), "--category", "memory", "--format", "json"]) == 0
    scenarios = json.loads(capsys.readouterr().out)

    assert [scenario["id"] for scenario in scenarios] == ["memory-recall"]
    assert scenarios[0]["category"] == "memory"
