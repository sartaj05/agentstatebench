import pytest

from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory


def _observation(output: str) -> AgentObservation:
    return AgentObservation(output=output, state=StateSnapshot())


def test_behavior_contains_matcher_accepts_different_wording() -> None:
    scenario = Scenario(
        id="contains",
        category=TestCategory.BEHAVIOR,
        prompt="greet",
        expected="hello",
        metadata={"matcher": "contains"},
    )

    result = compare_observations(
        scenario,
        _observation("Hello from the source agent"),
        _observation("Hello from the target agent"),
    )

    assert result.passed


def test_behavior_regex_matcher_checks_both_agents() -> None:
    scenario = Scenario(
        id="regex",
        category=TestCategory.BEHAVIOR,
        prompt="status",
        expected=r"status:\s+(ok|ready)",
        metadata={"matcher": "regex"},
    )

    result = compare_observations(
        scenario,
        _observation("status: ok"),
        _observation("status: ready"),
    )

    assert result.passed


def test_behavior_rejects_unknown_matcher() -> None:
    scenario = Scenario(
        id="invalid",
        category=TestCategory.BEHAVIOR,
        prompt="status",
        expected="ok",
        metadata={"matcher": "semantic"},
    )

    with pytest.raises(ValueError, match="Unsupported behavior matcher"):
        compare_observations(scenario, _observation("ok"), _observation("ok"))

