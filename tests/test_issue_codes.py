from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory


def test_state_drift_uses_a_stable_issue_code() -> None:
    scenario = Scenario(id="memory", category=TestCategory.MEMORY, prompt="inspect")
    result = compare_observations(
        scenario,
        AgentObservation(output="", state=StateSnapshot(memories={"key": "old"})),
        AgentObservation(output="", state=StateSnapshot(memories={"key": "new"})),
    )

    assert result.issues[0].code == "memory.state_drift"


def test_performance_budget_uses_a_stable_issue_code() -> None:
    scenario = Scenario(
        id="latency",
        category=TestCategory.PERFORMANCE,
        prompt="measure",
        metadata={"max_latency_ms": 1},
    )
    result = compare_observations(
        scenario,
        AgentObservation(output="", state=StateSnapshot()),
        AgentObservation(output="", state=StateSnapshot(), latency_ms=2),
    )

    assert result.issues[0].code == "performance.performance_budget"
