import json

import pytest

from agentstatebench.config import CONFIG_SCHEMA_VERSION, load_config, write_default_config


def test_default_config_declares_schema_version(tmp_path) -> None:
    config = load_config(write_default_config(tmp_path / "config.json"))

    assert config.schema_version == CONFIG_SCHEMA_VERSION


def test_unknown_config_schema_version_is_rejected(tmp_path) -> None:
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": "9.0",
                "source": {},
                "target": {},
                "scenarios": [{"id": "one", "category": "memory", "prompt": "x"}],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Unsupported config schema version"):
        load_config(path)

