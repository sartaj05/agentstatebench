import pytest

from agentstatebench.config import BenchmarkConfig, default_config


def test_adapter_type_defaults_to_mock() -> None:
    config = default_config()
    config["source"].pop("type")

    parsed = BenchmarkConfig.from_dict(config)

    assert parsed.source.get("type") is None


def test_adapter_type_must_be_a_non_empty_string() -> None:
    config = default_config()
    config["target"]["type"] = ""

    with pytest.raises(ValueError, match="target.*type"):
        BenchmarkConfig.from_dict(config)
