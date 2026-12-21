from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory


def _observation(state: StateSnapshot) -> AgentObservation:
    return AgentObservation(output="", state=state)


def test_memory_differences_include_added_removed_and_changed_keys() -> None:
    scenario = Scenario(id="memory-diff", category=TestCategory.MEMORY, prompt="inspect")

    result = compare_observations(
        scenario,
        _observation(StateSnapshot(memories={"removed": "old", "changed": "before"})),
        _observation(StateSnapshot(memories={"added": "new", "changed": "after"})),
    )

    assert "memory keys added in target: ['added']" in result.differences
    assert "memory keys removed from target: ['removed']" in result.differences
    assert "memory values changed: ['changed']" in result.differences


def test_tool_differences_include_added_and_removed_tools() -> None:
    scenario = Scenario(id="tool-diff", category=TestCategory.TOOLS, prompt="inspect")

    result = compare_observations(
        scenario,
        _observation(StateSnapshot(tools=("old-tool",))),
        _observation(StateSnapshot(tools=("new-tool",))),
    )

    assert "tools added in target: ['new-tool']" in result.differences
    assert "tools removed from target: ['old-tool']" in result.differences
