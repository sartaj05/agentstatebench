import json

from agentstatebench.cli import main


def test_export_state_writes_selected_adapter_state(tmp_path) -> None:
    config_path = tmp_path / "benchmark.json"
    output_path = tmp_path / "state.json"
    assert main(["init", str(config_path)]) == 0

    assert (
        main(
            [
                "export-state",
                str(config_path),
                "--adapter",
                "source",
                "--output",
                str(output_path),
            ]
        )
        == 0
    )

    exported = json.loads(output_path.read_text(encoding="utf-8"))
    assert exported["adapter"] == "source"
    assert exported["state"]["memories"]["favorite_color"] == "blue"
    assert len(exported["state"]["fingerprint"]) == 64


def test_export_state_can_redact_memory_values(tmp_path) -> None:
    config_path = tmp_path / "benchmark.json"
    output_path = tmp_path / "state.json"
    assert main(["init", str(config_path)]) == 0

    assert (
        main(
            [
                "export-state",
                str(config_path),
                "--output",
                str(output_path),
                "--redact-memory",
                "favorite_color",
            ]
        )
        == 0
    )

    exported = json.loads(output_path.read_text(encoding="utf-8"))
    assert exported["state"]["memories"]["favorite_color"] == "[REDACTED]"


def test_export_state_can_select_components(tmp_path) -> None:
    config_path = tmp_path / "benchmark.json"
    output_path = tmp_path / "state.json"
    assert main(["init", str(config_path)]) == 0

    assert (
        main(
            [
                "export-state",
                str(config_path),
                "--output",
                str(output_path),
                "--component",
                "memories",
            ]
        )
        == 0
    )

    exported = json.loads(output_path.read_text(encoding="utf-8"))
    assert exported["components"] == ["memories"]
    assert exported["state"]["permissions"] == []
    assert exported["state"]["tools"] == []
