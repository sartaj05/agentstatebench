"""Quality-gate evaluation for benchmark results."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .models import BenchmarkReport


def _validate_category_thresholds(
    category_thresholds: Mapping[str, float] | None,
) -> dict[str, float]:
    thresholds = {
        str(category).strip(): float(threshold)
        for category, threshold in (category_thresholds or {}).items()
    }
    for category, threshold in thresholds.items():
        if not category:
            raise ValueError("category threshold name must not be empty")
        if not 0 <= threshold <= 1:
            raise ValueError(f"category threshold for {category!r} must be between 0 and 1")
    return thresholds


def _category_threshold_reasons(
    categories: Mapping[str, Any],
    thresholds: Mapping[str, float],
) -> list[str]:
    reasons: list[str] = []
    for category, threshold in sorted(thresholds.items()):
        summary = categories.get(category, {})
        total = int(summary.get("total", 0))
        passed = int(summary.get("passed", 0))
        pass_rate = passed / total if total else 0.0
        if pass_rate < threshold:
            reasons.append(
                f"category {category} pass rate {pass_rate:.3f} is below required "
                f"{threshold:.3f}"
            )
    return reasons


def evaluate_quality_gate(
    report: BenchmarkReport,
    *,
    min_pass_rate: float | None = None,
    max_failures: int | None = None,
    fail_on_warning: bool = False,
    category_thresholds: Mapping[str, float] | None = None,
) -> tuple[bool, tuple[str, ...]]:
    """Evaluate optional thresholds and return pass/fail reasons."""

    if min_pass_rate is not None and not 0 <= min_pass_rate <= 1:
        raise ValueError("min_pass_rate must be between 0 and 1")
    if max_failures is not None and max_failures < 0:
        raise ValueError("max_failures must be at least 0")
    thresholds = _validate_category_thresholds(category_thresholds)

    summary = report.summary()
    reasons: list[str] = []
    if min_pass_rate is not None and report.pass_rate < min_pass_rate:
        reasons.append(
            f"pass rate {report.pass_rate:.3f} is below required {min_pass_rate:.3f}"
        )
    if max_failures is not None and summary["failed"] > max_failures:
        reasons.append(
            f"failed scenarios {summary['failed']} exceed maximum {max_failures}"
        )
    if fail_on_warning:
        warning_count = report.issue_summary()["by_severity"]["warning"]
        if warning_count:
            reasons.append(f"warning issues present: {warning_count}")
    reasons.extend(_category_threshold_reasons(report.category_summary(), thresholds))
    return not reasons, tuple(reasons)


def evaluate_saved_quality_gate(
    report: dict,
    *,
    min_pass_rate: float | None = None,
    max_failures: int | None = None,
    fail_on_warning: bool = False,
    category_thresholds: Mapping[str, float] | None = None,
) -> tuple[bool, tuple[str, ...]]:
    """Evaluate thresholds against a serialized JSON report."""

    if min_pass_rate is not None and not 0 <= min_pass_rate <= 1:
        raise ValueError("min_pass_rate must be between 0 and 1")
    if max_failures is not None and max_failures < 0:
        raise ValueError("max_failures must be at least 0")
    thresholds = _validate_category_thresholds(category_thresholds)
    summary = report.get("summary", {})
    total = int(summary.get("total", 0))
    passed = int(summary.get("passed", 0))
    failed = int(summary.get("failed", 0))
    pass_rate = 1.0 if total == 0 else passed / total
    reasons: list[str] = []
    if min_pass_rate is not None and pass_rate < min_pass_rate:
        reasons.append(f"pass rate {pass_rate:.3f} is below required {min_pass_rate:.3f}")
    if max_failures is not None and failed > max_failures:
        reasons.append(f"failed scenarios {failed} exceed maximum {max_failures}")
    if fail_on_warning:
        warning_count = report.get("issues", {}).get("by_severity", {}).get("warning", 0)
        if warning_count:
            reasons.append(f"warning issues present: {warning_count}")
    reasons.extend(_category_threshold_reasons(report.get("categories", {}), thresholds))
    return not reasons, tuple(reasons)

