from agentstatebench.adapters.mock import MockAgent
from agentstatebench.models import Scenario, TestCategory
from agentstatebench.runner import BenchmarkRunner


class ImportFailingAgent(MockAgent):
    def import_state(self, state, components):
        raise RuntimeError("state store unavailable")


def test_runner_captures_migration_failure_in_report() -> None:
    scenario = Scenario(id="migration", category=TestCategory.BEHAVIOR, prompt="hello")
    source = MockAgent({"memories": {}, "permissions": [], "tools": []}, name="source")
    target = ImportFailingAgent({"memories": {}, "permissions": [], "tools": []}, name="target")

    report = BenchmarkRunner(source, target, (scenario,)).run()

    assert report.migration_error == "RuntimeError: state store unavailable"
    assert not report.passed
    assert report.to_dict()["migration_error"] == "RuntimeError: state store unavailable"

