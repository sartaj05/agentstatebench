import pytest

from agentstatebench.cli import main
from agentstatebench.reporting.filtering import filter_report


def test_saved_report_can_be_filtered_by_category(tmp_path) -> None:
    config_path = tmp_path / "config.json"
    report_path = tmp_path / "report.json"

    assert main(["init", str(config_path)]) == 0
    assert main(["test", str(config_path), "--output", str(report_path)]) == 0

    assert main(["report", str(report_path), "--category", "memory", "--format", "json"]) == 0


def test_filter_report_recalculates_summary() -> None:
    report = {
        "comparisons": [
            {
                "scenario_id": "one",
                "category": "memory",
                "tags": ["smoke"],
                "passed": True,
                "issues": [],
                "source": {},
                "target": {},
            },
            {
                "scenario_id": "two",
                "category": "tools",
                "tags": ["slow"],
                "passed": False,
                "issues": [],
                "source": {},
                "target": {},
            },
        ],
        "summary": {"total": 2, "passed": 1, "failed": 1},
        "metrics": {},
    }

    filtered = filter_report(report, tags=("smoke",))

    assert filtered["summary"] == {"total": 1, "passed": 1, "failed": 0}
    assert filtered["categories"]["memory"]["total"] == 1

    with pytest.raises(ValueError, match="matched no scenarios"):
        filter_report(report, category="permissions")

