from agentstatebench.comparison import compare_observations
from agentstatebench.models import (
    AgentObservation,
    IssueSeverity,
    Scenario,
    StateSnapshot,
    TestCategory,
)


def _observation(output: str) -> AgentObservation:
    return AgentObservation(output=output, state=StateSnapshot())


def test_comparison_exposes_structured_error_issue() -> None:
    scenario = Scenario(
        id="strict-behavior",
        category=TestCategory.BEHAVIOR,
        prompt="status",
        expected="ready",
    )

    result = compare_observations(scenario, _observation("ready"), _observation("blocked"))
    data = result.to_dict()

    assert not result.passed
    assert data["issues"] == [
        {
            "code": "behavior.output_mismatch",
            "message": "target output 'blocked' does not match exact expected 'ready'",
            "severity": "error",
        }
    ]


def test_approximate_behavior_issue_is_a_warning() -> None:
    scenario = Scenario(
        id="approximate-behavior",
        category=TestCategory.BEHAVIOR,
        prompt="status",
        expected="ready",
        metadata={"matcher": "contains"},
    )
    result = compare_observations(scenario, _observation("ready"), _observation("blocked"))

    assert result.issues[0].severity is IssueSeverity.WARNING

