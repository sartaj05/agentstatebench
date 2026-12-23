"""Regression comparison between two saved benchmark reports."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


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


def compare_baseline(
    current: dict,
    baseline: dict,
    *,
    category_thresholds: Mapping[str, float] | None = None,
) -> dict:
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

    category_gates: list[dict[str, Any]] = []
    for category, threshold in sorted((category_thresholds or {}).items()):
        threshold = float(threshold)
        if not 0 <= threshold <= 1:
            raise ValueError(f"category threshold for {category!r} must be between 0 and 1")
        current_summary = current_categories.get(category, {})
        baseline_summary_for_category = baseline_categories.get(category, {})
        current_total = int(current_summary.get("total", 0))
        baseline_total = int(baseline_summary_for_category.get("total", 0))
        current_rate = (
            int(current_summary.get("passed", 0)) / current_total if current_total else 0.0
        )
        baseline_rate = (
            int(baseline_summary_for_category.get("passed", 0)) / baseline_total
            if baseline_total
            else 0.0
        )
        gate_passed = current_rate >= threshold
        category_gates.append(
            {
                "category": category,
                "threshold": threshold,
                "baseline_pass_rate": baseline_rate,
                "current_pass_rate": current_rate,
                "passed": gate_passed,
            }
        )
        if not gate_passed:
            regressions.append(
                f"{category} pass rate {current_rate:.3f} is below required {threshold:.3f}"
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
        "category_gates": category_gates,
        "regressions": regressions,
        "passed": not regressions,
    }

