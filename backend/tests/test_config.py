import json

from agentstatebench.config import load_config, select_scenarios, write_default_config


def test_default_config_can_be_written_and_loaded(tmp_path) -> None:
    path = write_default_config(tmp_path / "agentstatebench.json")

    config = load_config(path)

    assert config.project == "AgentStateBench local demo"
    assert len(config.scenarios) == 4
    assert config.migration_components == ("memories",)


def test_config_rejects_duplicate_scenario_ids(tmp_path) -> None:
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "source": {},
                "target": {},
                "scenarios": [
                    {"id": "same", "category": "memory", "prompt": "one"},
                    {"id": "same", "category": "memory", "prompt": "two"},
                ],
            }
        ),
        encoding="utf-8",
    )

    try:
        load_config(path)
    except ValueError as exc:
        assert "unique" in str(exc)
    else:
        raise AssertionError("duplicate scenario ids should fail validation")


def test_select_scenarios_filters_by_category_and_id(tmp_path) -> None:
    config = load_config(write_default_config(tmp_path / "config.json"))

    selected = select_scenarios(
        config.scenarios,
        category="memory",
        scenario_ids=("memory-recall",),
    )

    assert [scenario.id for scenario in selected] == ["memory-recall"]

