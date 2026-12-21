from agentstatebench.adapters.mock import MockAgent
from agentstatebench.models import Scenario, StateSnapshot, TestCategory
from agentstatebench.runner import BenchmarkRunner


class FailingAdapter:
    name = "failing"

    def run(self, scenario):
        raise RuntimeError(f"cannot execute {scenario.id}")

    def export_state(self):
        return StateSnapshot()

    def import_state(self, state, components):
        return None


def test_runner_captures_adapter_exceptions_in_report() -> None:
    scenario = Scenario(
        id="failure",
        category=TestCategory.BEHAVIOR,
        prompt="run",
    )
    target = MockAgent({"memories": {}, "permissions": [], "tools": []}, name="target")

    report = BenchmarkRunner(
        FailingAdapter(),
        target,
        (scenario,),
    ).run()
    comparison = report.comparisons[0]

    assert not report.passed
    assert comparison.source.error == "RuntimeError: cannot execute failure"
    assert "source execution failed" in comparison.differences[0]
    assert comparison.to_dict()["source"]["error"] == "RuntimeError: cannot execute failure"

