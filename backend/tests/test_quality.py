import pytest

from agentstatebench.adapters.mock import MockAgent
from agentstatebench.comparison import compare_observations
from agentstatebench.config import default_config
from agentstatebench.models import (
    AgentObservation,
    BenchmarkReport,
    Scenario,
    StateSnapshot,
    TestCategory,
)
from agentstatebench.quality import evaluate_quality_gate
from agentstatebench.runner import BenchmarkRunner


def _report_with_permission_drift():
    config = default_config()
    config["target"]["permissions"] = []
    scenarios = tuple(Scenario.from_dict(item) for item in config["scenarios"])
    return BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        scenarios,
    ).run()


def test_quality_gate_reports_threshold_failures() -> None:
    passed, reasons = evaluate_quality_gate(
        _report_with_permission_drift(),
        min_pass_rate=1.0,
        max_failures=0,
    )

    assert not passed
    assert len(reasons) == 2


def test_quality_gate_validates_threshold_values() -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        evaluate_quality_gate(_report_with_permission_drift(), min_pass_rate=1.1)
    with pytest.raises(ValueError, match="at least 0"):
        evaluate_quality_gate(_report_with_permission_drift(), max_failures=-1)


def test_quality_gate_can_fail_on_warning_issues() -> None:
    scenario = Scenario(
        id="warning",
        category=TestCategory.BEHAVIOR,
        prompt="status",
        expected="ready",
        metadata={"matcher": "contains"},
    )
    comparison = compare_observations(
        scenario,
        AgentObservation(output="ready", state=StateSnapshot()),
        AgentObservation(output="blocked", state=StateSnapshot()),
    )
    report = BenchmarkReport(
        project="warning",
        started_at="start",
        finished_at="finish",
        migration_components=(),
        comparisons=(comparison,),
    )

    passed, reasons = evaluate_quality_gate(report, fail_on_warning=True)

    assert passed is False
    assert "warning issues present: 1" in reasons


def test_quality_gate_can_enforce_category_threshold() -> None:
    passed, reasons = evaluate_quality_gate(
        _report_with_permission_drift(),
        category_thresholds={"permissions": 1.0},
    )

    assert passed is False
    assert reasons == ("category permissions pass rate 0.000 is below required 1.000",)


def test_quality_gate_validates_category_threshold() -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        evaluate_quality_gate(_report_with_permission_drift(), category_thresholds={"memory": 1.1})

