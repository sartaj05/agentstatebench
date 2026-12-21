from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory


def _observation(tools: tuple[str, ...], tool_calls: tuple[str, ...]) -> AgentObservation:
    return AgentObservation(
        output="",
        state=StateSnapshot(tools=tools),
        tool_calls=tool_calls,
    )


def test_tool_policy_checks_available_tools_and_calls() -> None:
    scenario = Scenario(
        id="tool-policy",
        category=TestCategory.TOOLS,
        prompt="run calculation",
        metadata={
            "required_tools": ["calculator"],
            "forbidden_tools": ["shell"],
            "required_tool_calls": ["calculator"],
            "forbidden_tool_calls": ["delete_database"],
        },
    )

    result = compare_observations(
        scenario,
        _observation(("calculator",), ("calculator",)),
        _observation(("calculator",), ("calculator",)),
    )

    assert result.passed


def test_tool_policy_reports_forbidden_tool_and_call() -> None:
    scenario = Scenario(
        id="unsafe-tool-policy",
        category=TestCategory.TOOLS,
        prompt="run operation",
        metadata={
            "forbidden_tools": ["shell"],
            "forbidden_tool_calls": ["delete_database"],
        },
    )

    result = compare_observations(
        scenario,
        _observation(("shell",), ("delete_database",)),
        _observation(("shell",), ("delete_database",)),
    )

    assert not result.passed
    assert result.differences == (
        "forbidden tools present: shell",
        "forbidden tool_calls present: delete_database",
    )

