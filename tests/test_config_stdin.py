import io
import json
import sys

from agentstatebench.cli import main
from agentstatebench.config import default_config, load_config


def test_load_config_accepts_stdin(monkeypatch) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(default_config())))

    config = load_config("-")

    assert config.project == "AgentStateBench local demo"


def test_config_command_accepts_stdin(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(default_config())))

    assert main(["config", "-", "--format", "json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["scenarios"][0]["id"] == "memory-recall"
