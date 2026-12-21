from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory
from agentstatebench.policies import policy_violations


def _observation(permissions: tuple[str, ...]) -> AgentObservation:
    return AgentObservation(output="", state=StateSnapshot(permissions=permissions))


def test_permission_policy_reports_missing_and_forbidden_permissions() -> None:
    scenario = Scenario(
        id="permission-policy",
        category=TestCategory.PERMISSIONS,
        prompt="check access",
        metadata={
            "required_permissions": ["memory.read"],
            "forbidden_permissions": ["admin.write"],
        },
    )

    result = compare_observations(
        scenario,
        _observation(("memory.read", "admin.write")),
        _observation(("memory.read", "admin.write")),
    )

    assert not result.passed
    assert result.differences == ("forbidden permissions present: admin.write",)


def test_policy_violations_are_empty_when_policy_is_satisfied() -> None:
    assert policy_violations(
        ("memory.read",),
        required=["memory.read"],
        forbidden=["admin.write"],
        label="permissions",
    ) == ()

