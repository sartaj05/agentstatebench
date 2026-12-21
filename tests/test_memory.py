from agentstatebench.adapters.memory import InMemoryMemoryStore
from agentstatebench.adapters.mock import MockAgent
from agentstatebench.models import Scenario, TestCategory


def test_memory_store_can_set_snapshot_and_replace_values() -> None:
    store = InMemoryMemoryStore({"favorite_color": "blue"})

    store.set("timezone", "UTC")
    snapshot = store.snapshot()
    store.replace({"language": "Python"})

    assert snapshot == {"favorite_color": "blue", "timezone": "UTC"}
    assert store.get("favorite_color") is None
    assert store.get("language") == "Python"


def test_mock_agent_uses_memory_store_for_migration() -> None:
    source = MockAgent({"memories": {}, "permissions": [], "tools": []}, name="source")
    target = MockAgent({"memories": {}, "permissions": [], "tools": []}, name="target")
    remember = Scenario(
        id="remember",
        category=TestCategory.MEMORY,
        prompt="remember project=AgentStateBench",
    )
    recall = Scenario(
        id="recall",
        category=TestCategory.MEMORY,
        prompt="recall project",
    )

    source.run(remember)
    target.import_state(source.export_state(), ("memories",))

    assert target.run(recall).output == "AgentStateBench"

