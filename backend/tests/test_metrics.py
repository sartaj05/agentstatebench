from agentstatebench.adapters.mock import MockAgent
from agentstatebench.config import default_config
from agentstatebench.models import Scenario
from agentstatebench.reporting.metrics import latency_percentiles
from agentstatebench.runner import BenchmarkRunner


def test_report_aggregates_latency_tokens_and_error_counts() -> None:
    config = default_config()
    scenarios = tuple(Scenario.from_dict(item) for item in config["scenarios"])
    report = BenchmarkRunner(
        MockAgent(config["source"], name="source"),
        MockAgent(config["target"], name="target"),
        scenarios,
    ).run()

    metrics = report.to_dict()["metrics"]

    assert metrics["scenario_count"] == 4
    assert metrics["source_total_tokens"] > 0
    assert metrics["target_total_tokens"] > 0
    assert metrics["source_error_count"] == 0
    assert metrics["target_error_count"] == 0
    assert metrics["source_average_latency_ms"] >= 0
    assert metrics["source_p50_latency_ms"] >= 0
    assert metrics["source_p95_latency_ms"] >= metrics["source_p50_latency_ms"]
    assert metrics["target_p99_latency_ms"] >= metrics["target_p95_latency_ms"]
    assert metrics["source_total_attempts"] == 4
    assert metrics["target_retry_count"] == 0


def test_latency_percentiles_interpolate_between_observations() -> None:
    assert latency_percentiles([1, 2, 3, 4]) == {
        "p50_latency_ms": 2.5,
        "p95_latency_ms": 3.85,
        "p99_latency_ms": 3.97,
    }

