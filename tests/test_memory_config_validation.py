import pytest

from agentstatebench.config import BenchmarkConfig, default_config


@pytest.mark.parametrize("field", ["backend", "namespace", "path"])
def test_memory_config_fields_must_be_non_empty_strings(field: str) -> None:
    config = default_config()
    config["source"]["memory"] = {field: ""}

    with pytest.raises(ValueError, match=f"memory\\.{field}"):
        BenchmarkConfig.from_dict(config)


def test_memory_config_must_be_an_object() -> None:
    config = default_config()
    config["target"]["memory"] = "sqlite"

    with pytest.raises(ValueError, match="memory must be an object"):
        BenchmarkConfig.from_dict(config)
