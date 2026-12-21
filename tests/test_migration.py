from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.runner import BenchmarkRunner


def _objects():
    config = default_config()
    scenarios = tuple(Scenario.from_dict(item) for item in config["scenarios"])
    return config, scenarios


def test_migration_summary_records_applied_state_changes() -> None:
    config, scenarios = _objects()
    report = BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        scenarios,
        migration_components=("memories",),
    ).run()

    assert report.migration["applied"] is True
    assert report.migration["dry_run"] is False
    assert report.migration["changed_components"] == ["memories"]
    assert (
        report.migration["source_fingerprint"]
        == report.migration["target_after_fingerprint"]
    )
    assert (
        report.migration["source_fingerprint"]
        != report.migration["target_before_fingerprint"]
    )


def test_dry_run_does_not_import_state() -> None:
    config, scenarios = _objects()
    report = BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        scenarios,
        migration_components=("memories",),
        dry_run=True,
    ).run()

    assert report.migration["applied"] is False
    assert report.migration["dry_run"] is True
    assert (
        report.migration["target_before_fingerprint"]
        == report.migration["target_after_fingerprint"]
    )
    assert not report.passed

