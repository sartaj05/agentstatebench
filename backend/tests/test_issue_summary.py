from agentstatebench.comparison import compare_observations
from agentstatebench.models import (
    AgentObservation,
    BenchmarkReport,
    Scenario,
    StateSnapshot,
    TestCategory,
)


def test_report_summarizes_issue_severity_counts() -> None:
    scenario = Scenario(
        id="warning",
        category=TestCategory.BEHAVIOR,
        prompt="status",
        expected="ready",
        metadata={"matcher": "contains"},
    )
    observation = AgentObservation(output="blocked", state=StateSnapshot())
    comparison = compare_observations(scenario, observation, observation)
    report = BenchmarkReport(
        project="issues",
        started_at="start",
        finished_at="finish",
        migration_components=(),
        comparisons=(comparison,),
    )

    summary = report.to_dict()["issues"]

    assert summary["total"] == 2
    assert summary["by_severity"]["warning"] == 2
    assert summary["by_severity"]["error"] == 0

