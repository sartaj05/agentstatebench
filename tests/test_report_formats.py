from xml.etree.ElementTree import fromstring

from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.reporting.html import render_html
from agentstatebench.reporting.junit import render_junit
from agentstatebench.reporting.markdown import render_markdown
from agentstatebench.runner import BenchmarkRunner


def _report_dict() -> dict:
    config = default_config()
    scenarios = tuple(Scenario.from_dict(item) for item in config["scenarios"])
    report = BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        scenarios,
    ).run()
    return report.to_dict()


def test_markdown_report_contains_summary_and_scenarios() -> None:
    report = _report_dict()
    markdown = render_markdown(report)

    assert "# AgentStateBench benchmark" in markdown
    assert "| memory-recall |  | memory | PASS |" in markdown
    assert f"**Run ID:** {report['run_id']}" in markdown
    assert "**Adapters:** source -> target" in markdown
    assert "**Duration:**" in markdown
    assert "**Latency p95:**" in markdown


def test_console_report_contains_run_id() -> None:
    from agentstatebench.reporting.console import render_text

    report = _report_dict()
    rendered = render_text(report)
    assert f"Run ID: {report['run_id']}" in rendered
    assert "Duration:" in rendered
    assert "Latency p95:" in rendered


def test_html_report_contains_run_id_and_adapters() -> None:
    report = _report_dict()
    html = render_html(report)

    assert report["run_id"] in html
    assert "source" in html and "target" in html
    assert "Target p95" in html
    assert "Pass rate" in html
    assert "Structured issues" in html
    assert "No structured issues." in html


def test_html_report_renders_structured_issue_details() -> None:
    report = _report_dict()
    report["comparisons"][0]["issues"] = [
        {"code": "memory.state_drift", "message": "memory changed", "severity": "error"}
    ]
    report["issues"] = {"total": 1, "by_severity": {"info": 0, "warning": 0, "error": 1}}

    html = render_html(report)

    assert "memory.state_drift" in html
    assert "memory changed" in html
    assert "Structured issues" in html
    assert "No structured issues." not in html


def test_junit_report_is_valid_xml() -> None:
    report = _report_dict()
    xml = render_junit(report)
    root = fromstring(xml)

    assert root.tag == "testsuite"
    assert root.attrib["id"] == report["run_id"]
    assert root.attrib["tests"] == "4"
    assert root.attrib["failures"] == "0"
    assert len(root.findall("testcase")) == 4

