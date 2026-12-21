import pytest

from agentstatebench.config import default_config, select_scenarios
from agentstatebench.models import Scenario


def _scenarios() -> tuple[Scenario, ...]:
    config = default_config()
    config["scenarios"][0]["tags"] = ["smoke", "memory"]
    config["scenarios"][1]["tags"] = ["smoke", "behavior"]
    return tuple(Scenario.from_dict(item) for item in config["scenarios"])


def test_scenario_selection_supports_excluded_ids_and_tags() -> None:
    selected = select_scenarios(
        _scenarios(),
        exclude_scenario_ids=("behavior-echo",),
        exclude_tags=("smoke",),
    )

    assert [scenario.id for scenario in selected] == [
        "permission-invariant",
        "tool-compatibility",
    ]


def test_unknown_excluded_scenario_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown excluded scenario id"):
        select_scenarios(_scenarios(), exclude_scenario_ids=("missing",))
