import json

from agentstatebench.adapters.factory import build_adapter
from agentstatebench.cli import main


def test_import_state_applies_selected_components(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    state_path = tmp_path / "state.json"
    database_path = tmp_path / "target.db"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["target"] = {
        "type": "mock",
        "memory": {"backend": "sqlite", "path": str(database_path)},
        "memories": {},
        "permissions": [],
        "tools": [],
    }
    config_path.write_text(json.dumps(config), encoding="utf-8")
    state_path.write_text(
        json.dumps(
            {
                "state": {
                    "memories": {"favorite_color": "blue"},
                    "permissions": ["memory.read"],
                    "tools": ["calculator"],
                }
            }
        ),
        encoding="utf-8",
    )

    assert (
        main(
            [
                "import-state",
                str(config_path),
                str(state_path),
                "--adapter",
                "target",
                "--component",
                "memories",
            ]
        )
        == 0
    )
    capsys.readouterr()

    adapter = build_adapter(config["target"], name="target")
    try:
        assert adapter.export_state().memories == {"favorite_color": "blue"}
        assert adapter.export_state().permissions == ()
    finally:
        adapter.close()
