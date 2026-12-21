"""Self-contained HTML rendering for benchmark reports."""

from __future__ import annotations

from html import escape
from typing import Any


def render_html(report: dict[str, Any]) -> str:
    summary = report.get("summary", {})
    rows = []
    for comparison in report.get("comparisons", []):
        passed = bool(comparison.get("passed"))
        status = "PASS" if passed else "FAIL"
        differences = "<br>".join(escape(str(item)) for item in comparison.get("differences", []))
        rows.append(
            "<tr>"
            f"<td>{escape(str(comparison.get('scenario_id', '')))}</td>"
            f"<td>{escape(str(comparison.get('category', '')))}</td>"
            f"<td class={'pass' if passed else 'fail'}>{status}</td>"
            f"<td>{differences}</td>"
            "</tr>"
        )
    category_rows = []
    for category, category_summary in report.get("categories", {}).items():
        category_rows.append(
            "<tr>"
            f"<td>{escape(str(category))}</td>"
            f"<td>{category_summary.get('passed', 0)}/{category_summary.get('total', 0)}</td>"
            f"<td>{category_summary.get('failed', 0)}</td>"
            "</tr>"
        )
    baseline_html = ""
    baseline = report.get("baseline_comparison")
    if baseline is not None:
        baseline_status = "PASSED" if baseline.get("passed") else "REGRESSION"
        baseline_class = "pass" if baseline.get("passed") else "fail"
        baseline_html = (
            f"<p>Baseline: <strong class=\"{baseline_class}\">{baseline_status}</strong></p>"
            + "".join(
                f"<p class=\"fail\">Regression: {escape(str(item))}</p>"
                for item in baseline.get("regressions", [])
            )
        )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AgentStateBench report</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 2rem; color: #172033; }}
    .summary {{ display: flex; gap: 1rem; margin: 1rem 0 2rem; }}
    .card {{ border: 1px solid #d9dfeb; border-radius: .5rem; padding: 1rem; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border-bottom: 1px solid #d9dfeb; padding: .7rem; text-align: left; }}
    .pass {{ color: #147d4f; font-weight: 700; }}
    .fail {{ color: #b42318; font-weight: 700; }}
  </style>
</head>
<body>
  <h1>{escape(str(report.get('project', 'AgentStateBench report')))}</h1>
  <p>Run ID: <code>{escape(str(report.get('run_id', 'unknown')))}</code></p>
  <p>Adapters: <code>{escape(str(report.get('adapters', {}).get('source', 'source')))}</code>
    &rarr; <code>{escape(str(report.get('adapters', {}).get('target', 'target')))}</code></p>
  <p>Status: <strong class={'pass' if report.get('status') == 'passed' else 'fail'}>
    {escape(str(report.get('status', 'unknown')).upper())}</strong></p>
  {baseline_html}
  <div class="summary">
    <div class="card"><strong>Total</strong><br>{summary.get('total', 0)}</div>
    <div class="card"><strong>Passed</strong><br>{summary.get('passed', 0)}</div>
    <div class="card"><strong>Failed</strong><br>{summary.get('failed', 0)}</div>
    <div class="card"><strong>Duration</strong><br>{report.get('duration_ms', 0):g}ms</div>
    <div class="card"><strong>Latency p95</strong><br>
      source={report.get('metrics', {}).get('source_p95_latency_ms', 0):g}ms;
      target={report.get('metrics', {}).get('target_p95_latency_ms', 0):g}ms</div>
  </div>
  <h2>Categories</h2>
  <table>
    <thead><tr><th>Category</th><th>Passed</th><th>Failed</th></tr></thead>
    <tbody>{''.join(category_rows)}</tbody>
  </table>
  <h2>Scenarios</h2>
  <table>
    <thead><tr><th>Scenario</th><th>Category</th><th>Status</th><th>Differences</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
</body>
</html>
"""

