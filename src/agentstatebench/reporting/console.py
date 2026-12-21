"""Compact terminal rendering for benchmark reports."""

from __future__ import annotations

from typing import Any


def render_text(report: dict[str, Any]) -> str:
    summary = report.get("summary", {})
    lines = [
        f"Project: {report.get('project', 'Unknown')}",
        f"Run ID: {report.get('run_id', 'unknown')}",
        f"Status: {str(report.get('status', 'unknown')).upper()}",
        f"Results: {summary.get('passed', 0)}/{summary.get('total', 0)} passed",
        f"Duration: {report.get('duration_ms', 0):g}ms",
        f"Latency p95: source={report.get('metrics', {}).get('source_p95_latency_ms', 0):g}ms "
        f"target={report.get('metrics', {}).get('target_p95_latency_ms', 0):g}ms",
        f"Issues: {report.get('issues', {}).get('total', 0)}",
        "",
        "Categories:",
    ]
    if report.get("baseline_comparison") is not None:
        baseline = report["baseline_comparison"]
        lines.append(f"Baseline: {'PASSED' if baseline.get('passed') else 'REGRESSION'}")
        for regression in baseline.get("regressions", []):
            lines.append(f"  - {regression}")
        lines.append("")
    for category, category_summary in report.get("categories", {}).items():
        lines.append(
            f"  {category}: {category_summary.get('passed', 0)}/"
            f"{category_summary.get('total', 0)} passed"
        )
    lines.extend([
        "",
        "Scenarios:",
    ])
    for comparison in report.get("comparisons", []):
        status = "PASS" if comparison.get("passed") else "FAIL"
        line = f"  [{status}] {comparison.get('scenario_id')} ({comparison.get('category')})"
        if comparison.get("description"):
            line += f" - {comparison['description']}"
        differences = comparison.get("differences", [])
        if differences:
            line += f": {'; '.join(differences)}"
        lines.append(line)
    return "\n".join(lines)

