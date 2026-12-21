from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory


def _observation(output: str) -> AgentObservation:
    return AgentObservation(output=output, state=StateSnapshot())


def test_json_behavior_matcher_ignores_formatting_and_key_order() -> None:
    scenario = Scenario(
        id="json-output",
        category=TestCategory.BEHAVIOR,
        prompt="return json",
        expected='{"answer": 42, "ok": true}',
        metadata={"matcher": "json"},
    )

    result = compare_observations(
        scenario,
        _observation('{"ok":true,"answer":42}'),
        _observation('{\n  "answer": 42,\n  "ok": true\n}'),
    )

    assert result.passed


def test_json_behavior_matcher_rejects_invalid_or_different_json() -> None:
    scenario = Scenario(
        id="json-output",
        category=TestCategory.BEHAVIOR,
        prompt="return json",
        expected='{"answer": 42}',
        metadata={"matcher": "json"},
    )

    result = compare_observations(
        scenario,
        _observation('{"answer": 42}'),
        _observation("not json"),
    )

    assert not result.passed
    assert any("target output" in difference for difference in result.differences)
