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


def validate_report(report: Any, *, strict: bool = False) -> tuple[str, ...]:
    """Return human-readable validation errors for a serialized report."""

    errors: list[str] = []
    if not isinstance(report, Mapping):
        return ("report must be a JSON object",)

    for field in _REQUIRED_ROOT_FIELDS:
        if field not in report:
            errors.append(f"missing required field: {field}")
    if report.get("schema_version") != "1.0":
        errors.append("schema_version must be '1.0'")

    if not isinstance(report.get("run_id"), str) or not report.get("run_id"):
        errors.append("run_id must be a non-empty string")
    adapters = report.get("adapters")
    if not isinstance(adapters, Mapping):
        errors.append("adapters must be an object")
    else:
        for label in ("source", "target"):
            if not isinstance(adapters.get(label), str) or not adapters.get(label):
                errors.append(f"adapters.{label} must be a non-empty string")
    for field in ("categories", "issues", "metrics"):
        if field in report and not isinstance(report[field], Mapping):
            errors.append(f"{field} must be an object")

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
            if "passed" in comparison and not isinstance(comparison["passed"], bool):
                errors.append(f"comparison {index} passed must be a boolean")
            for observation_field in ("source", "target"):
                if observation_field in comparison and not isinstance(
                    comparison[observation_field], Mapping
                ):
                    errors.append(
                        f"comparison {index} {observation_field} must be an object"
                    )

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

    if strict:
        if status != "passed":
            errors.append("strict validation requires a passed report")
        issues = report.get("issues", {})
        if isinstance(issues, Mapping) and issues.get("total", 0) != 0:
            errors.append("strict validation does not allow report issues")

    return tuple(errors)
