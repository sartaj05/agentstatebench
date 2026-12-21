"""Quality-gate evaluation for benchmark results."""

from __future__ import annotations

from .models import BenchmarkReport


def evaluate_quality_gate(
    report: BenchmarkReport,
    *,
    min_pass_rate: float | None = None,
    max_failures: int | None = None,
    fail_on_warning: bool = False,
) -> tuple[bool, tuple[str, ...]]:
    """Evaluate optional thresholds and return pass/fail reasons."""

    if min_pass_rate is not None and not 0 <= min_pass_rate <= 1:
        raise ValueError("min_pass_rate must be between 0 and 1")
    if max_failures is not None and max_failures < 0:
        raise ValueError("max_failures must be at least 0")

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
    return not reasons, tuple(reasons)


def evaluate_saved_quality_gate(
    report: dict,
    *,
    min_pass_rate: float | None = None,
    max_failures: int | None = None,
    fail_on_warning: bool = False,
) -> tuple[bool, tuple[str, ...]]:
    """Evaluate thresholds against a serialized JSON report."""

    if min_pass_rate is not None and not 0 <= min_pass_rate <= 1:
        raise ValueError("min_pass_rate must be between 0 and 1")
    if max_failures is not None and max_failures < 0:
        raise ValueError("max_failures must be at least 0")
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
    return not reasons, tuple(reasons)

