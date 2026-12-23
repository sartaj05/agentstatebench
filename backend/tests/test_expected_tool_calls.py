from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory


def _observation(calls: tuple[str, ...]) -> AgentObservation:
    return AgentObservation(output="", state=StateSnapshot(), tool_calls=calls)


def test_expected_tool_calls_check_order() -> None:
    scenario = Scenario(
        id="calls",
        category=TestCategory.TOOLS,
        prompt="run",
        metadata={"expected_tool_calls": ["search", "calculator"]},
    )

    result = compare_observations(
        scenario,
        _observation(("search", "calculator")),
        _observation(("search", "calculator")),
    )

    assert result.passed


def test_expected_tool_calls_report_order_drift() -> None:
    scenario = Scenario(
        id="calls",
        category=TestCategory.TOOLS,
        prompt="run",
        metadata={"expected_tool_calls": ["search", "calculator"]},
    )

    result = compare_observations(
        scenario,
        _observation(("search", "calculator")),
        _observation(("calculator", "search")),
    )

    assert not result.passed
    assert any("target tool_calls" in difference for difference in result.differences)

