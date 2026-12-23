import pytest

from agentstatebench.models import Scenario


def _scenario(metadata: dict) -> dict:
    return {
        "id": "validated",
        "category": "behavior",
        "prompt": "hello",
        "metadata": metadata,
    }


def test_scenario_rejects_unknown_behavior_matcher() -> None:
    with pytest.raises(ValueError, match="unsupported matcher"):
        Scenario.from_dict(_scenario({"matcher": "semantic"}))


def test_scenario_rejects_malformed_policy_values() -> None:
    with pytest.raises(ValueError, match="expected_tools"):
        Scenario.from_dict(_scenario({"expected_tools": "calculator"}))


def test_scenario_rejects_negative_performance_budget() -> None:
    with pytest.raises(ValueError, match="max_latency_ms"):
        Scenario.from_dict(_scenario({"max_latency_ms": -1}))
