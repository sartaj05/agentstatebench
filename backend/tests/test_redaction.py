import json

from agentstatebench.cli import main
from agentstatebench.models import (
    AgentObservation,
    BenchmarkReport,
    ComparisonIssue,
    ScenarioComparison,
    StateSnapshot,
    TestCategory,
)


def test_state_snapshot_redacts_selected_memory_keys() -> None:
    snapshot = StateSnapshot(memories={"secret": "value", "public": "visible"})

    data = snapshot.to_dict(redact_memory_keys=("secret",))

    assert data["memories"] == {"public": "visible", "secret": "[REDACTED]"}


def test_state_snapshot_redacts_sensitive_keys_by_default() -> None:
    snapshot = StateSnapshot(
        memories={
            "api_key": "key-value",
            "password": "password-value",
            "token_count": "5",
            "public": "visible",
        }
    )

    data = snapshot.to_dict()

    assert data["memories"] == {
        "api_key": "[REDACTED]",
        "password": "[REDACTED]",
        "public": "visible",
        "token_count": "5",
    }


def test_report_redacts_sensitive_values_from_output_and_issues() -> None:
    state = StateSnapshot(memories={"access_token": "top-secret"})
    observation = AgentObservation(output="top-secret", state=state)
    comparison = ScenarioComparison(
        scenario_id="secret",
        category=TestCategory.MEMORY,
        passed=False,
        differences=("target output was top-secret",),
        source=observation,
        target=observation,
        issues=(ComparisonIssue(code="memory.state_drift", message="found top-secret"),),
    )
    report = BenchmarkReport(
        project="redaction",
        started_at="start",
        finished_at="finish",
        migration_components=(),
        comparisons=(comparison,),
    )

    data = report.to_dict()

    serialized = json.dumps(data)
    assert "top-secret" not in serialized
    assert data["comparisons"][0]["source"]["output"] == "[REDACTED]"
    assert data["comparisons"][0]["issues"][0]["message"] == "found [REDACTED]"


def test_cli_redacts_memory_values_in_saved_report(tmp_path) -> None:
    config_path = tmp_path / "config.json"
    report_path = tmp_path / "report.json"

    assert main(["init", str(config_path)]) == 0
    assert (
        main(
            [
                "test",
                str(config_path),
                "--output",
                str(report_path),
                "--redact-memory",
                "favorite_color",
            ]
        )
        == 0
    )

    report = json.loads(report_path.read_text(encoding="utf-8"))
    memory = report["comparisons"][0]["source"]["state"]["memories"]
    assert memory["favorite_color"] == "[REDACTED]"
    assert memory["timezone"] == "UTC"

