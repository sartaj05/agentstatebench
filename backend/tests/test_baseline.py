import json

from agentstatebench.cli import main
from agentstatebench.reporting.baseline import compare_baseline


def _report(status: str, failed: int, category_failed: int, failed_ids: list[str]) -> dict:
    comparisons = [
        {
            "scenario_id": scenario_id,
            "category": "behavior",
            "passed": scenario_id not in failed_ids,
        }
        for scenario_id in ["one", "two"]
    ]
    return {
        "status": status,
        "summary": {"total": 2, "passed": 2 - failed, "failed": failed},
        "categories": {
            "behavior": {
                "total": 2,
                "passed": 2 - category_failed,
                "failed": category_failed,
            }
        },
        "comparisons": comparisons,
    }


def test_baseline_detects_regressions_and_new_failures() -> None:
    result = compare_baseline(
        _report("failed", 1, 1, ["two"]),
        _report("passed", 0, 0, []),
    )

    assert result["passed"] is False
    assert result["new_failures"] == ["two"]
    assert result["regressions"]
    assert result["category_deltas"] == [
        {
            "category": "behavior",
            "baseline_failed": 0,
            "current_failed": 1,
            "delta": 1,
        }
    ]


def test_baseline_enforces_category_thresholds() -> None:
    result = compare_baseline(
        _report("failed", 1, 1, ["two"]),
        _report("passed", 0, 0, []),
        category_thresholds={"behavior": 1.0},
    )

    assert result["passed"] is False
    assert result["category_gates"] == [
        {
            "category": "behavior",
            "threshold": 1.0,
            "baseline_pass_rate": 1.0,
            "current_pass_rate": 0.5,
            "passed": False,
        }
    ]
    assert "behavior pass rate 0.500 is below required 1.000" in result["regressions"]


def test_report_command_can_fail_on_baseline_regression(tmp_path) -> None:
    baseline = tmp_path / "baseline.json"
    current = tmp_path / "current.json"
    baseline.write_text(json.dumps(_report("passed", 0, 0, [])), encoding="utf-8")
    current.write_text(json.dumps(_report("failed", 1, 1, ["two"])), encoding="utf-8")

    assert main(["report", str(current), "--baseline", str(baseline), "--fail-on-regression"]) == 1

