import json

import pytest

from agentstatebench.config import load_config


def _write_config(path, memory_path: str) -> None:
    path.write_text(
        json.dumps(
            {
                "project": "environment test",
                "source": {
                    "type": "mock",
                    "memory": {"backend": "sqlite", "path": memory_path},
                },
                "target": {"type": "mock"},
                "scenarios": [
                    {"id": "echo", "category": "behavior", "prompt": "hello"}
                ],
            }
        ),
        encoding="utf-8",
    )


def test_config_expands_environment_variables(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("ASB_MEMORY_DB", str(tmp_path / "agent.db"))
    path = tmp_path / "config.json"
    _write_config(path, "${ASB_MEMORY_DB}")

    config = load_config(path)

    assert config.source["memory"]["path"] == str(tmp_path / "agent.db")


def test_config_rejects_missing_environment_variables(tmp_path) -> None:
    path = tmp_path / "config.json"
    _write_config(path, "${ASB_MISSING_DB}")

    with pytest.raises(ValueError, match="Environment variable is not set"):
        load_config(path)


def test_config_uses_environment_variable_default(tmp_path) -> None:
    path = tmp_path / "config.json"
    _write_config(path, "${ASB_DEFAULT_DB:-fallback.db}")

    config = load_config(path)

    assert config.source["memory"]["path"] == "fallback.db"

