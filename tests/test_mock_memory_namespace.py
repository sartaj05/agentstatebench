from agentstatebench.adapters.mock import MockAgent
from agentstatebench.models import Scenario, TestCategory


def test_mock_agent_uses_configured_memory_namespace() -> None:
    agent = MockAgent(
        {
            "memory": {"namespace": "profile"},
            "memories": {"favorite_color": "blue"},
            "permissions": [],
            "tools": [],
        },
        name="source",
    )
    try:
        recall = Scenario(
            id="recall",
            category=TestCategory.MEMORY,
            prompt="recall favorite_color",
        )
        remember = Scenario(
            id="remember",
            category=TestCategory.MEMORY,
            prompt="remember timezone=UTC",
        )

        assert agent.run(recall).output == "blue"
        agent.run(remember)
        assert agent.export_state().memories == {
            "favorite_color": "blue",
            "timezone": "UTC",
        }
    finally:
        agent.close()
