from agentstatebench.models import Scenario, TestCategory


def test_scenario_from_dict_parses_category_and_expected_value() -> None:
    scenario = Scenario.from_dict(
        {
            "id": "remember-color",
            "category": "memory",
            "prompt": "recall favorite_color",
            "expected": "blue",
        }
    )

    assert scenario.category is TestCategory.MEMORY
    assert scenario.expected == "blue"

