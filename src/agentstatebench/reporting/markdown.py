"""Markdown rendering for benchmark reports."""

from __future__ import annotations

from typing import Any


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def render_markdown(report: dict[str, Any]) -> str:
    summary = report.get("summary", {})
    lines = [
        f"# {report.get('project', 'AgentStateBench report')}",
        "",
        f"**Status:** {str(report.get('status', 'unknown')).upper()}",
        f"**Run ID:** {report.get('run_id', 'unknown')}",
        f"**Adapters:** {report.get('adapters', {}).get('source', 'source')} -> "
        f"{report.get('adapters', {}).get('target', 'target')}",
        f"**Results:** {summary.get('passed', 0)}/{summary.get('total', 0)} passed",
        f"**Duration:** {report.get('duration_ms', 0):g}ms",
        f"**Latency p95:** source={report.get('metrics', {}).get('source_p95_latency_ms', 0):g}ms; "
        f"target={report.get('metrics', {}).get('target_p95_latency_ms', 0):g}ms",
        "",
        "## Categories",
        "",
        "| Category | Passed | Failed |",
        "| --- | ---: | ---: |",
    ]
    baseline = report.get("baseline_comparison")
    if baseline is not None:
        lines.append(f"**Baseline:** {'PASSED' if baseline.get('passed') else 'REGRESSION'}")
        lines.extend(f"- Regression: {item}" for item in baseline.get("regressions", []))
        lines.append("")
    for category, category_summary in report.get("categories", {}).items():
        lines.append(
            f"| {_cell(str(category))} | {category_summary.get('passed', 0)}/"
            f"{category_summary.get('total', 0)} | {category_summary.get('failed', 0)} |"
        )
    lines.extend(
        [
            "",
            "## Scenarios",
            "",
            "| Scenario | Description | Category | Status | Differences |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for comparison in report.get("comparisons", []):
        status = "PASS" if comparison.get("passed") else "FAIL"
        differences = "; ".join(str(item) for item in comparison.get("differences", []))
        lines.append(
            f"| {_cell(str(comparison.get('scenario_id', '')))} | "
            f"{_cell(str(comparison.get('description') or ''))} | "
            f"{_cell(str(comparison.get('category', '')))} | {status} | {_cell(differences)} |"
        )
    return "\n".join(lines) + "\n"

