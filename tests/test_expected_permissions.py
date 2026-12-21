import pytest

from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory


def _observation(permissions: tuple[str, ...]) -> AgentObservation:
    return AgentObservation(output="", state=StateSnapshot(permissions=permissions))


def test_expected_permissions_pass_for_both_agents() -> None:
    scenario = Scenario(
        id="permissions",
        category=TestCategory.PERMISSIONS,
        prompt="check",
        metadata={"expected_permissions": ["memory.read"]},
    )

    result = compare_observations(
        scenario,
        _observation(("memory.read",)),
        _observation(("memory.read",)),
    )

    assert result.passed


def test_expected_permissions_report_drift() -> None:
    scenario = Scenario(
        id="permissions",
        category=TestCategory.PERMISSIONS,
        prompt="check",
        metadata={"expected_permissions": ["memory.read"]},
    )

    result = compare_observations(
        scenario,
        _observation(("memory.read",)),
        _observation(("admin",)),
    )

    assert not result.passed
    assert any("target permissions" in difference for difference in result.differences)


def test_expected_permissions_validate_shape() -> None:
    scenario = Scenario(
        id="permissions",
        category=TestCategory.PERMISSIONS,
        prompt="check",
        metadata={"expected_permissions": "memory.read"},
    )

    with pytest.raises(ValueError, match="expected_permissions"):
        compare_observations(scenario, _observation(()), _observation(()))

