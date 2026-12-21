from agentstatebench.adapters.memory import InMemoryMemoryStore, SqliteMemoryStore
from agentstatebench.adapters.mock import MockAgent
from agentstatebench.models import Scenario, TestCategory


def test_in_memory_store_delete_and_clear() -> None:
    store = InMemoryMemoryStore({"a": "1", "b": "2"})

    assert store.delete("a") is True
    assert store.delete("missing") is False
    store.clear()

    assert store.snapshot() == {}


def test_sqlite_store_delete_and_clear(tmp_path) -> None:
    with SqliteMemoryStore(tmp_path / "memory.db") as store:
        store.set("a", "1")
        assert store.delete("a") is True
        store.set("b", "2")
        store.clear()
        assert store.snapshot() == {}


def test_mock_agent_supports_forget_and_clear_prompts() -> None:
    agent = MockAgent(
        {"memories": {"a": "1", "b": "2"}, "permissions": [], "tools": []},
        name="mock",
    )
    forget = Scenario(id="forget", category=TestCategory.MEMORY, prompt="forget a")
    clear = Scenario(id="clear", category=TestCategory.MEMORY, prompt="clear memory")

    assert agent.run(forget).output == "forgot a"
    assert agent.run(clear).state.memories == {}

