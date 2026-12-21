from agentstatebench.models import AgentObservation, Scenario, StateSnapshot, TestCategory
from agentstatebench.runner import BenchmarkRunner


class CloseTrackingAdapter:
    def __init__(self, name: str) -> None:
        self.name = name
        self.closed = False

    def run(self, scenario):
        return AgentObservation(output="ready", state=StateSnapshot())

    def export_state(self):
        return StateSnapshot()

    def import_state(self, state, components):
        return None

    def close(self):
        self.closed = True


def test_runner_closes_owned_adapters_by_default() -> None:
    scenario = Scenario(id="close", category=TestCategory.BEHAVIOR, prompt="ready")
    source = CloseTrackingAdapter("source")
    target = CloseTrackingAdapter("target")

    BenchmarkRunner(source, target, (scenario,)).run()

    assert source.closed is True
    assert target.closed is True


def test_runner_can_leave_adapters_open() -> None:
    scenario = Scenario(id="open", category=TestCategory.BEHAVIOR, prompt="ready")
    source = CloseTrackingAdapter("source")
    target = CloseTrackingAdapter("target")

    BenchmarkRunner(source, target, (scenario,), close_adapters=False).run()

    assert source.closed is False
    assert target.closed is False

