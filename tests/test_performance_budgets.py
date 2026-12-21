from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory


def _observation(latency_ms: float, token_count: int) -> AgentObservation:
    return AgentObservation(
        output="",
        state=StateSnapshot(),
        latency_ms=latency_ms,
        token_count=token_count,
    )


def test_performance_budgets_fail_when_target_exceeds_limits() -> None:
    scenario = Scenario(
        id="budget",
        category=TestCategory.PERFORMANCE,
        prompt="measure",
        metadata={"max_latency_ms": 10, "max_token_count": 5, "max_slowdown_ratio": 20},
    )

    result = compare_observations(scenario, _observation(1, 2), _observation(12, 6))

    assert not result.passed
    assert len(result.differences) == 2


def test_performance_budgets_pass_within_limits() -> None:
    scenario = Scenario(
        id="budget",
        category=TestCategory.PERFORMANCE,
        prompt="measure",
        metadata={"max_latency_ms": 10, "max_token_count": 5, "max_slowdown_ratio": 10},
    )

    result = compare_observations(scenario, _observation(1, 2), _observation(5, 4))

    assert result.passed

