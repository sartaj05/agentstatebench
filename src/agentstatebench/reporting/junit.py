"""JUnit XML rendering for CI systems."""

from __future__ import annotations

from xml.etree.ElementTree import Element, SubElement, tostring


def render_junit(report: dict) -> str:
    comparisons = report.get("comparisons", [])
    failures = [comparison for comparison in comparisons if not comparison.get("passed")]
    suite = Element(
        "testsuite",
        {
            "name": str(report.get("project", "AgentStateBench")),
            "id": str(report.get("run_id", "")),
            "tests": str(len(comparisons)),
            "failures": str(len(failures)),
        },
    )
    for comparison in comparisons:
        testcase = SubElement(
            suite,
            "testcase",
            {
                "classname": str(comparison.get("category", "unknown")),
                "name": str(comparison.get("scenario_id", "unknown")),
            },
        )
        if not comparison.get("passed"):
            failure = SubElement(testcase, "failure")
            failure.set("message", "; ".join(comparison.get("differences", [])))
    xml = tostring(suite, encoding="unicode")
    return f'<?xml version="1.0" encoding="UTF-8"?>\n{xml}\n'

