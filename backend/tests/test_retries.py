from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory
from agentstatebench.runner import BenchmarkRunner


class FlakyAdapter:
    def __init__(self, name: str) -> None:
        self.name = name
        self.calls = 0

    def run(self, scenario):
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("temporary failure")
        return AgentObservation(output="ready", state=StateSnapshot())

    def export_state(self):
        return StateSnapshot()

    def import_state(self, state, components):
        return None


def test_runner_retries_transient_scenario_failures() -> None:
    scenario = Scenario(
        id="retry",
        category=TestCategory.BEHAVIOR,
        prompt="ready",
        expected="ready",
        metadata={"retries": 1},
    )
    source = FlakyAdapter("source")
    target = FlakyAdapter("target")

    report = BenchmarkRunner(source, target, (scenario,)).run()

    assert report.passed
    assert source.calls == 2
    assert report.comparisons[0].source.attempts == 2
    assert report.comparisons[0].target.attempts == 2


def test_runner_reports_attempt_count_after_final_failure() -> None:
    scenario = Scenario(
        id="no-retry",
        category=TestCategory.BEHAVIOR,
        prompt="ready",
        metadata={"retries": 2},
    )

    class AlwaysFail(FlakyAdapter):
        def run(self, scenario):
            self.calls += 1
            raise RuntimeError("permanent failure")

    report = BenchmarkRunner(AlwaysFail("source"), FlakyAdapter("target"), (scenario,)).run()

    assert not report.passed
    assert report.comparisons[0].source.attempts == 3
    assert "permanent failure" in report.comparisons[0].source.error


def test_runner_applies_retry_backoff(monkeypatch) -> None:
    scenario = Scenario(
        id="backoff",
        category=TestCategory.BEHAVIOR,
        prompt="ready",
        expected="ready",
        metadata={"retries": 1, "retry_delay_ms": 50},
    )
    delays = []
    monkeypatch.setattr("agentstatebench.runner.time.sleep", delays.append)

    report = BenchmarkRunner(FlakyAdapter("source"), FlakyAdapter("target"), (scenario,)).run()

    assert report.passed
    assert delays == [0.05, 0.05]

