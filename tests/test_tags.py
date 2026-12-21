from agentstatebench.config import default_config, select_scenarios
from agentstatebench.models import Scenario, TestCategory


def test_scenario_tags_are_normalized_and_deduplicated() -> None:
    scenario = Scenario.from_dict(
        {
            "id": "tagged",
            "category": "memory",
            "prompt": "recall key",
            "tags": [" smoke ", "memory", "smoke", ""],
        }
    )

    assert scenario.tags == ("smoke", "memory")


def test_tag_filter_requires_all_requested_tags() -> None:
    config = default_config()
    config["scenarios"][0]["tags"] = ["smoke", "memory"]
    config["scenarios"][1]["tags"] = ["smoke"]
    scenarios = tuple(Scenario.from_dict(item) for item in config["scenarios"])

    selected = select_scenarios(scenarios, tags=("smoke", "memory"))

    assert [scenario.id for scenario in selected] == ["memory-recall"]
    assert selected[0].category is TestCategory.MEMORY

