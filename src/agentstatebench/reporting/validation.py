"""Validation helpers for saved benchmark report dictionaries."""

from __future__ import annotations

from typing import Any, Mapping


_REQUIRED_ROOT_FIELDS = (
    "run_id",
    "schema_version",
    "project",
    "status",
    "comparisons",
    "summary",
    "categories",
    "issues",
    "metrics",
)


def validate_report(report: Any) -> tuple[str, ...]:
    """Return human-readable validation errors for a serialized report."""

    errors: list[str] = []
    if not isinstance(report, Mapping):
        return ("report must be a JSON object",)

    for field in _REQUIRED_ROOT_FIELDS:
        if field not in report:
            errors.append(f"missing required field: {field}")

    comparisons = report.get("comparisons")
    if not isinstance(comparisons, list):
        errors.append("comparisons must be an array")
        comparisons = []
    else:
        for index, comparison in enumerate(comparisons):
            if not isinstance(comparison, Mapping):
                errors.append(f"comparison {index} must be an object")
                continue
            for field in ("scenario_id", "category", "passed", "source", "target"):
                if field not in comparison:
                    errors.append(f"comparison {index} missing required field: {field}")

    summary = report.get("summary")
    if not isinstance(summary, Mapping):
        errors.append("summary must be an object")
    else:
        passed = sum(bool(item.get("passed")) for item in comparisons if isinstance(item, Mapping))
        expected = {
            "total": len(comparisons),
            "passed": passed,
            "failed": len(comparisons) - passed,
        }
        for field, value in expected.items():
            if summary.get(field) != value:
                errors.append(
                    f"summary.{field} is {summary.get(field)!r}; expected {value}"
                )

    status = report.get("status")
    if status not in {"passed", "failed"}:
        errors.append("status must be 'passed' or 'failed'")
    elif status == "passed" and any(
        isinstance(item, Mapping) and not item.get("passed") for item in comparisons
    ):
        errors.append("status is passed but at least one comparison failed")
    elif status == "failed" and not any(
        isinstance(item, Mapping) and not item.get("passed") for item in comparisons
    ):
        errors.append("status is failed but all comparisons passed")

    return tuple(errors)
