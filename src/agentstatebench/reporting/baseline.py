"""Regression comparison between two saved benchmark reports."""

from __future__ import annotations


def _summary(report: dict) -> dict:
    summary = report.get("summary", {})
    total = int(summary.get("total", 0))
    passed = int(summary.get("passed", 0))
    failed = int(summary.get("failed", total - passed))
    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "pass_rate": 1.0 if total == 0 else passed / total,
    }


def compare_baseline(current: dict, baseline: dict) -> dict:
    """Return regression details for a current report versus a baseline."""

    current_summary = _summary(current)
    baseline_summary = _summary(baseline)
    regressions: list[str] = []
    if current_summary["pass_rate"] < baseline_summary["pass_rate"]:
        regressions.append(
            f"pass rate decreased from {baseline_summary['pass_rate']:.3f} "
            f"to {current_summary['pass_rate']:.3f}"
        )
    if current_summary["failed"] > baseline_summary["failed"]:
        regressions.append(
            f"failed scenarios increased from {baseline_summary['failed']} "
            f"to {current_summary['failed']}"
        )

    baseline_categories = baseline.get("categories", {})
    current_categories = current.get("categories", {})
    category_deltas: list[dict[str, int | str]] = []
    for category in sorted(set(baseline_categories) | set(current_categories)):
        baseline_failed = baseline_categories.get(category, {}).get("failed", 0)
        current_failed = current_categories.get(category, {}).get("failed", 0)
        category_deltas.append(
            {
                "category": category,
                "baseline_failed": baseline_failed,
                "current_failed": current_failed,
                "delta": current_failed - baseline_failed,
            }
        )
        if current_failed > baseline_failed:
            regressions.append(
                f"{category} failures increased from {baseline_failed} to {current_failed}"
            )

    baseline_failed_ids = {
        item.get("scenario_id")
        for item in baseline.get("comparisons", [])
        if not item.get("passed")
    }
    current_failed_ids = {
        item.get("scenario_id")
        for item in current.get("comparisons", [])
        if not item.get("passed")
    }
    return {
        "baseline_status": baseline.get("status", "unknown"),
        "current_status": current.get("status", "unknown"),
        "baseline": baseline_summary,
        "current": current_summary,
        "new_failures": sorted(current_failed_ids - baseline_failed_ids),
        "fixed_failures": sorted(baseline_failed_ids - current_failed_ids),
        "category_deltas": category_deltas,
        "regressions": regressions,
        "passed": not regressions,
    }

