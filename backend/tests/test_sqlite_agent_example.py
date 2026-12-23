from agentstatebench.models import Scenario, TestCategory
from examples.sqlite_agent import SqliteAgentAdapter, main


def test_sqlite_agent_persists_memory_between_instances(tmp_path) -> None:
    path = tmp_path / "agent.db"
    first = SqliteAgentAdapter(
        {"memory_path": path, "memories": {"favorite_color": "blue"}},
        name="first",
    )
    first.run(Scenario(id="remember", category=TestCategory.MEMORY, prompt="remember city=Delhi"))
    first.close()

    second = SqliteAgentAdapter({"memory_path": path}, name="second")
    try:
        assert second.run(
            Scenario(id="recall", category=TestCategory.MEMORY, prompt="recall city")
        ).output == "Delhi"
    finally:
        second.close()


def test_sqlite_agent_example_runs() -> None:
    assert main() == 0
