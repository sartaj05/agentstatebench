from agentstatebench.comparison import compare_observations
from agentstatebench.models import AgentObservation, Scenario, StateSnapshot


def test_scenario_description_is_preserved_in_comparison() -> None:
    scenario = Scenario.from_dict(
        {
            "id": "recall",
            "category": "memory",
            "prompt": "recall color",
            "description": "Checks that a migrated preference remains available.",
        }
    )
    observation = AgentObservation(output="blue", state=StateSnapshot())

    result = compare_observations(scenario, observation, observation)

    assert result.description == "Checks that a migrated preference remains available."
    assert result.to_dict()["description"].startswith("Checks that")

