from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.reporting.validation import validate_report
from agentstatebench.runner import BenchmarkRunner


def _report_dict() -> dict:
    config = default_config()
    report = BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        tuple(Scenario.from_dict(item) for item in config["scenarios"]),
    ).run()
    return report.to_dict()


def test_validate_report_accepts_runner_output() -> None:
    assert validate_report(_report_dict()) == ()


def test_validate_report_detects_inconsistent_summary() -> None:
    report = _report_dict()
    report["summary"]["passed"] = 0

    errors = validate_report(report)

    assert any(error.startswith("summary.passed") for error in errors)


def test_validate_report_checks_adapter_and_comparison_shapes() -> None:
    report = _report_dict()
    report["adapters"]["source"] = ""
    report["comparisons"][0]["passed"] = "yes"

    errors = validate_report(report)

    assert "adapters.source must be a non-empty string" in errors
    assert "comparison 0 passed must be a boolean" in errors


def test_strict_validation_rejects_a_failed_report() -> None:
    report = _report_dict()
    report["status"] = "failed"

    errors = validate_report(report, strict=True)

    assert "strict validation requires a passed report" in errors
