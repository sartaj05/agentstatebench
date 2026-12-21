from pathlib import Path

from agentstatebench.config import load_config


def test_advanced_example_config_is_valid() -> None:
    config = load_config(Path("examples/advanced-benchmark.json"))

    assert config.project == "AgentStateBench advanced local example"
    assert len(config.scenarios) == 5
    assert config.scenarios[3].metadata["expected_tool_calls"] == ["calculator"]
