from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.reporting.history import list_history, load_history, save_history
from agentstatebench.runner import BenchmarkRunner


def _report():
    config = default_config()
    scenarios = tuple(Scenario.from_dict(item) for item in config["scenarios"])
    return BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        scenarios,
        project=config["project"],
    ).run()


def test_history_saves_and_lists_reports(tmp_path) -> None:
    report = _report()

    first = save_history(report, tmp_path / "history")
    second = save_history(report, tmp_path / "history")
    paths = list_history(tmp_path / "history")

    assert first != second
    assert len(paths) == 2
    assert load_history(paths[0])["status"] == "passed"
    assert report.run_id in first.name

