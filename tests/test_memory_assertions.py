import pytest

from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory


def _observation(memories: dict[str, str]) -> AgentObservation:
    return AgentObservation(output="", state=StateSnapshot(memories=memories))


def test_memory_assertions_pass_for_expected_values() -> None:
    scenario = Scenario(
        id="expected-memory",
        category=TestCategory.MEMORY,
        prompt="recall color",
        metadata={"expected_memories": {"color": "blue"}},
    )

    result = compare_observations(
        scenario,
        _observation({"color": "blue"}),
        _observation({"color": "blue"}),
    )

    assert result.passed


def test_memory_assertions_report_wrong_target_value() -> None:
    scenario = Scenario(
        id="wrong-memory",
        category=TestCategory.MEMORY,
        prompt="recall color",
        metadata={"expected_memories": {"color": "blue"}},
    )

    result = compare_observations(
        scenario,
        _observation({"color": "blue"}),
        _observation({"color": "green"}),
    )

    assert not result.passed
    assert any("target memory 'color'" in difference for difference in result.differences)


def test_memory_assertions_validate_metadata_shape() -> None:
    scenario = Scenario(
        id="invalid-memory",
        category=TestCategory.MEMORY,
        prompt="recall color",
        metadata={"expected_memories": ["color"]},
    )

    with pytest.raises(ValueError, match="expected_memories must be an object"):
        compare_observations(scenario, _observation({}), _observation({}))

