from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.reporting.filtering import filter_report
from agentstatebench.reporting.html import render_html
from agentstatebench.reporting.markdown import render_markdown
from agentstatebench.runner import BenchmarkRunner


def test_filtered_html_and_markdown_show_only_selected_category() -> None:
    config = default_config()
    report = BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        tuple(Scenario.from_dict(item) for item in config["scenarios"]),
    ).run()
    filtered = filter_report(report.to_dict(), category="memory")
    filtered["baseline_comparison"] = {
        "passed": False,
        "regressions": ["memory failures increased"],
    }

    html = render_html(filtered)
    markdown = render_markdown(filtered)

    assert "memory-recall" in html and "behavior-echo" not in html
    assert "| memory | 1/1 | 0 |" in markdown
    assert "**Baseline:** REGRESSION" in markdown
    assert "memory failures increased" in html
    assert "behavior-echo" not in markdown
