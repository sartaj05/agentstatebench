"""Compact terminal rendering for benchmark reports."""

from __future__ import annotations

from typing import Any


def render_text(report: dict[str, Any]) -> str:
    summary = report.get("summary", {})
    lines = [
        f"Project: {report.get('project', 'Unknown')}",
        f"Status: {str(report.get('status', 'unknown')).upper()}",
        f"Results: {summary.get('passed', 0)}/{summary.get('total', 0)} passed",
        "",
        "Scenarios:",
    ]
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

