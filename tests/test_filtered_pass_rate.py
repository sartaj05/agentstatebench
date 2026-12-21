from agentstatebench.reporting.filtering import filter_report


def test_filtered_report_recalculates_pass_rate() -> None:
    report = {
        "comparisons": [
            {"scenario_id": "pass", "category": "behavior", "passed": True},
            {"scenario_id": "fail", "category": "behavior", "passed": False},
        ],
        "metrics": {},
    }

    filtered = filter_report(report, scenario_ids=("pass",))

    assert filtered["pass_rate"] == 1.0
