"""Self-contained HTML rendering for benchmark reports."""

from __future__ import annotations

from html import escape
from typing import Any


def _number(value: Any, suffix: str = "") -> str:
    """Format a report number without assuming every report is freshly generated."""

    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return f"{escape(str(value))}{suffix}"
    if number.is_integer():
        rendered = str(int(number))
    else:
        rendered = f"{number:.2f}".rstrip("0").rstrip(".")
    return f"{rendered}{suffix}"


def _status_class(passed: bool) -> str:
    return "pass" if passed else "fail"


def render_html(report: dict[str, Any]) -> str:
    """Render a readable, portable report with summary and issue details."""

    summary = report.get("summary", {})
    metrics = report.get("metrics", {})
    issues = report.get("issues", {})
    total = summary.get("total", 0)
    passed = summary.get("passed", 0)
    failed = summary.get("failed", 0)
    pass_rate = report.get("pass_rate")
    if pass_rate is None:
        pass_rate = 0 if not total else passed / total

    scenario_rows = []
    issue_rows = []
    for comparison in report.get("comparisons", []):
        scenario_id = escape(str(comparison.get("scenario_id", "")))
        category = escape(str(comparison.get("category", "")))
        passed_scenario = bool(comparison.get("passed"))
        status = "PASS" if passed_scenario else "FAIL"
        differences = "<br>".join(
            escape(str(item)) for item in comparison.get("differences", [])
        ) or "&mdash;"
        scenario_rows.append(
            "<tr>"
            f"<td><code>{scenario_id}</code></td>"
            f"<td>{category}</td>"
            f'<td><span class="status {_status_class(passed_scenario)}">{status}</span></td>'
            f"<td>{differences}</td>"
            "</tr>"
        )
        for issue in comparison.get("issues", []):
            severity = str(issue.get("severity", "info")).lower()
            issue_rows.append(
                "<tr>"
                f"<td><code>{scenario_id}</code></td>"
                f'<td><span class="severity {escape(severity)}">{escape(severity)}</span></td>'
                f"<td><code>{escape(str(issue.get('code', 'unknown')))}</code></td>"
                f"<td>{escape(str(issue.get('message', '')))}</td>"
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
        baseline_passed = bool(baseline.get("passed"))
        baseline_status = "PASSED" if baseline_passed else "REGRESSION"
        regressions = "".join(
            f'<li class="fail">{escape(str(item))}</li>'
            for item in baseline.get("regressions", [])
        )
        baseline_html = (
            '<section class="callout">'
            f'<strong>Baseline: <span class="{_status_class(baseline_passed)}">'
            f"{baseline_status}</span></strong>"
            f"<ul>{regressions}</ul>"
            "</section>"
        )

    if not issue_rows:
        issue_rows.append(
            '<tr><td colspan="4" class="empty">No structured issues.</td></tr>'
        )

    status = str(report.get("status", "unknown")).lower()
    status_class = "pass" if status == "passed" else "fail"
    adapter_names = report.get("adapters", {})
    issue_total = issues.get("total", 0)
    target_p95 = _number(metrics.get("target_p95_latency_ms", 0), "ms")

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AgentStateBench report</title>
  <style>
    :root {{ color-scheme: light; font-family: system-ui, sans-serif; }}
    body {{ background: #f6f8fb; color: #172033; margin: 0; }}
    main {{ margin: 0 auto; max-width: 1180px; padding: 2rem; }}
    h1 {{ margin-bottom: .35rem; }}
    h2 {{ margin-top: 2rem; }}
    .muted {{ color: #5d6b82; }}
    .status, .severity {{ border-radius: 999px; display: inline-block; font-size: .78rem;
      font-weight: 700; letter-spacing: .04em; padding: .2rem .55rem; text-transform: uppercase; }}
    .pass {{ color: #147d4f; }}
    .fail {{ color: #b42318; }}
    .status.pass {{ background: #dcfae6; }}
    .status.fail {{ background: #fee4e2; }}
    .severity.info {{ background: #e0f2fe; color: #075985; }}
    .severity.warning {{ background: #fef3c7; color: #92400e; }}
    .severity.error {{ background: #fee4e2; color: #991b1b; }}
    .summary {{ display: grid; gap: .85rem;
      grid-template-columns: repeat(auto-fit, minmax(135px, 1fr));
      margin: 1.5rem 0; }}
    .card, .panel, .callout {{ background: #fff; border: 1px solid #d9dfeb; border-radius: .7rem;
      box-shadow: 0 2px 8px #1720330d; }}
    .card {{ padding: 1rem; }}
    .card-label {{ color: #5d6b82; font-size: .78rem; text-transform: uppercase; }}
    .card-value {{ display: block; font-size: 1.55rem; font-weight: 700; margin-top: .35rem; }}
    .panel {{ overflow-x: auto; padding: 1rem; }}
    .callout {{ margin: 1rem 0; padding: 1rem; }}
    .callout ul {{ margin-bottom: 0; }}
    table {{ border-collapse: collapse; min-width: 620px; width: 100%; }}
    th, td {{ border-bottom: 1px solid #e7ebf2; padding: .75rem; text-align: left;
      vertical-align: top; }}
    th {{ color: #5d6b82; font-size: .78rem; text-transform: uppercase; }}
    tr:last-child td {{ border-bottom: 0; }}
    .empty {{ color: #5d6b82; text-align: center; }}
    code {{ background: #eef2f7; border-radius: .25rem; padding: .1rem .25rem; }}
    @media (max-width: 640px) {{ main {{ padding: 1rem; }} }}
  </style>
</head>
<body>
  <main>
    <h1>{escape(str(report.get('project', 'AgentStateBench report')))}</h1>
    <p class="muted">Run ID: <code>{escape(str(report.get('run_id', 'unknown')))}</code></p>
    <p class="muted">Adapters: <code>{escape(str(adapter_names.get('source', 'source')))}</code>
      &rarr; <code>{escape(str(adapter_names.get('target', 'target')))}</code>
      &middot; Status: <span class="status {status_class}">{escape(status)}</span></p>
    {baseline_html}
    <section class="summary" aria-label="Report summary">
      <div class="card"><span class="card-label">Pass rate</span>
        <span class="card-value">{_number(float(pass_rate) * 100, '%')}</span></div>
      <div class="card"><span class="card-label">Scenarios</span>
        <span class="card-value">{escape(str(total))}</span></div>
      <div class="card"><span class="card-label">Passed</span>
        <span class="card-value pass">{escape(str(passed))}</span></div>
      <div class="card"><span class="card-label">Failed</span>
        <span class="card-value fail">{escape(str(failed))}</span></div>
      <div class="card"><span class="card-label">Issues</span>
        <span class="card-value">{escape(str(issue_total))}</span></div>
      <div class="card"><span class="card-label">Duration</span>
        <span class="card-value">{_number(report.get('duration_ms', 0), 'ms')}</span></div>
      <div class="card"><span class="card-label">Target p95</span>
        <span class="card-value">{target_p95}</span></div>
    </section>

    <h2>Categories</h2>
    <div class="panel"><table>
      <thead><tr><th>Category</th><th>Passed</th><th>Failed</th></tr></thead>
      <tbody>{''.join(category_rows)}</tbody>
    </table></div>

    <h2>Scenarios</h2>
    <div class="panel"><table>
      <thead><tr><th>Scenario</th><th>Category</th><th>Status</th><th>Differences</th></tr></thead>
      <tbody>{''.join(scenario_rows)}</tbody>
    </table></div>

    <h2>Structured issues</h2>
    <div class="panel"><table>
      <thead><tr><th>Scenario</th><th>Severity</th><th>Code</th><th>Message</th></tr></thead>
      <tbody>{''.join(issue_rows)}</tbody>
    </table></div>
  </main>
</body>
</html>
"""

