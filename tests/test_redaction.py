import json

from agentstatebench.cli import main
from agentstatebench.models import StateSnapshot


def test_state_snapshot_redacts_selected_memory_keys() -> None:
    snapshot = StateSnapshot(memories={"secret": "value", "public": "visible"})

    data = snapshot.to_dict(redact_memory_keys=("secret",))

    assert data["memories"] == {"public": "visible", "secret": "[REDACTED]"}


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

