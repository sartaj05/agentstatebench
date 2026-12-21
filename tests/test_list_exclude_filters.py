import json

from agentstatebench.cli import main


def test_list_command_can_exclude_scenarios_by_tag(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    assert main(["init", str(config_path)]) == 0
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["scenarios"][0]["tags"] = ["smoke"]
    config_path.write_text(json.dumps(config), encoding="utf-8")
    capsys.readouterr()

    assert main(["list", str(config_path), "--exclude-tag", "smoke", "--format", "json"]) == 0
    scenarios = json.loads(capsys.readouterr().out)
    assert "memory-recall" not in [scenario["id"] for scenario in scenarios]
