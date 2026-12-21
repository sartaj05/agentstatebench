from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory


def _observation(tools: tuple[str, ...]) -> AgentObservation:
    return AgentObservation(output="", state=StateSnapshot(tools=tools))


def test_expected_tools_pass_for_matching_sets() -> None:
    scenario = Scenario(
        id="tools",
        category=TestCategory.TOOLS,
        prompt="check",
        metadata={"expected_tools": ["calculator"]},
    )

    result = compare_observations(
        scenario,
        _observation(("calculator",)),
        _observation(("calculator",)),
    )

    assert result.passed


def test_expected_tools_report_target_drift() -> None:
    scenario = Scenario(
        id="tools",
        category=TestCategory.TOOLS,
        prompt="check",
        metadata={"expected_tools": ["calculator"]},
    )

    result = compare_observations(scenario, _observation(("calculator",)), _observation(("shell",)))

    assert not result.passed
    assert any("target tools" in difference for difference in result.differences)

