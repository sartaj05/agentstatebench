"""Filtering and summary recalculation for saved report dictionaries."""

from __future__ import annotations

from .metrics import latency_percentiles


def filter_report(
    report: dict,
    *,
    category: str | None = None,
    status: str | None = None,
    scenario_ids: tuple[str, ...] = (),
    tags: tuple[str, ...] = (),
    exclude_scenario_ids: tuple[str, ...] = (),
    exclude_tags: tuple[str, ...] = (),
    limit: int | None = None,
    sort_by: str | None = None,
) -> dict:
    """Return a filtered report copy with consistent summaries and metrics."""

    requested_ids = set(scenario_ids)
    requested_tags = set(tags)
    excluded_ids = set(exclude_scenario_ids)
    excluded_tags = set(exclude_tags)
    if status not in {None, "passed", "failed"}:
        raise ValueError("Report status filter must be 'passed' or 'failed'")
    if limit is not None and limit < 1:
        raise ValueError("Report limit must be at least 1")
    if sort_by not in {
        None,
        "scenario",
        "category",
        "status",
        "source-latency",
        "target-latency",
    }:
        raise ValueError("Unsupported report sort field")
    comparisons = [
        comparison
        for comparison in report.get("comparisons", [])
        if (category is None or comparison.get("category") == category)
        and (status is None or comparison.get("passed") is (status == "passed"))
        and (not requested_ids or comparison.get("scenario_id") in requested_ids)
        and requested_tags.issubset(set(comparison.get("tags", [])))
        and comparison.get("scenario_id") not in excluded_ids
        and not excluded_tags.intersection(comparison.get("tags", []))
    ]
    if sort_by == "scenario":
        comparisons.sort(key=lambda item: str(item.get("scenario_id", "")))
    elif sort_by == "category":
        comparisons.sort(
            key=lambda item: (
                str(item.get("category", "")),
                str(item.get("scenario_id", "")),
            )
        )
    elif sort_by == "status":
        comparisons.sort(
            key=lambda item: (bool(item.get("passed")), str(item.get("scenario_id", "")))
        )
    elif sort_by in {"source-latency", "target-latency"}:
        adapter = sort_by.split("-", 1)[0]
        comparisons.sort(
            key=lambda item: float(item.get(adapter, {}).get("latency_ms", 0) or 0)
        )
    if limit is not None:
        comparisons = comparisons[:limit]
    if not comparisons:
        raise ValueError("Report filters matched no scenarios")

    filtered = dict(report)
    filtered["comparisons"] = comparisons
    passed = sum(bool(item.get("passed")) for item in comparisons)
    filtered["summary"] = {
        "total": len(comparisons),
        "passed": passed,
        "failed": len(comparisons) - passed,
    }
    filtered["pass_rate"] = round(passed / len(comparisons), 3)
    categories: dict[str, dict[str, int]] = {}
    issue_severity = {"info": 0, "warning": 0, "error": 0}
    issue_total = 0
    for comparison in comparisons:
        category_name = comparison.get("category", "unknown")
        category_summary = categories.setdefault(
            category_name, {"total": 0, "passed": 0, "failed": 0}
        )
        category_summary["total"] += 1
        category_summary["passed" if comparison.get("passed") else "failed"] += 1
        for issue in comparison.get("issues", []):
            issue_total += 1
            severity = issue.get("severity", "error")
            issue_severity[severity] = issue_severity.get(severity, 0) + 1
    filtered["categories"] = categories
    filtered["issues"] = {"total": issue_total, "by_severity": issue_severity}
    metrics = dict(report.get("metrics", {}))
    metrics["scenario_count"] = len(comparisons)
    for adapter_key in ("source", "target"):
        latencies = [item.get(adapter_key, {}).get("latency_ms", 0) for item in comparisons]
        tokens = [item.get(adapter_key, {}).get("token_count") or 0 for item in comparisons]
        prefix = f"{adapter_key}_"
        metrics[f"{prefix}total_latency_ms"] = round(sum(latencies), 3)
        metrics[f"{prefix}average_latency_ms"] = round(sum(latencies) / len(latencies), 3)
        metrics.update(
            {f"{prefix}{key}": value for key, value in latency_percentiles(latencies).items()}
        )
        metrics[f"{prefix}total_tokens"] = sum(tokens)
        metrics[f"{prefix}error_count"] = sum(
            item.get(adapter_key, {}).get("error") is not None for item in comparisons
        )
        attempts = [item.get(adapter_key, {}).get("attempts", 1) or 1 for item in comparisons]
        metrics[f"{prefix}total_attempts"] = sum(attempts)
        metrics[f"{prefix}retry_count"] = sum(max(attempt - 1, 0) for attempt in attempts)
    filtered["metrics"] = metrics
    return filtered

