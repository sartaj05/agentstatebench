import json

import pytest

from agentstatebench.cli import main
from agentstatebench.config import write_default_config


def test_write_default_config_requires_force_to_overwrite(tmp_path) -> None:
    path = write_default_config(tmp_path / "config.json")

    with pytest.raises(FileExistsError):
        write_default_config(path)

    write_default_config(path, force=True)
    assert json.loads(path.read_text(encoding="utf-8"))["project"] == "AgentStateBench local demo"


def test_cli_init_force_overwrites_existing_file(tmp_path) -> None:
    path = tmp_path / "config.json"
    path.write_text("{}", encoding="utf-8")

    assert main(["init", str(path), "--force"]) == 0
    assert "AgentStateBench local demo" in path.read_text(encoding="utf-8")

