import os

import pytest

from agentstatebench.adapters.openai_compatible import OpenAICompatibleAdapter
from agentstatebench.models import Scenario, TestCategory


@pytest.mark.integration
def test_openai_compatible_live_adapter() -> None:
    """Exercise a configured OpenAI-compatible endpoint when integration vars exist."""

    base_url = os.getenv("AGENTSTATEBENCH_INTEGRATION_BASE_URL")
    api_key = os.getenv("AGENTSTATEBENCH_INTEGRATION_API_KEY")
    model = os.getenv("AGENTSTATEBENCH_INTEGRATION_MODEL", "gpt-4o-mini")
    if not base_url or not api_key:
        pytest.skip(
            "set AGENTSTATEBENCH_INTEGRATION_BASE_URL and "
            "AGENTSTATEBENCH_INTEGRATION_API_KEY to run live integration tests"
        )

    adapter = OpenAICompatibleAdapter(
        {"base_url": base_url, "api_key": api_key, "model": model},
        name="integration-openai",
    )
    try:
        observation = adapter.run(
            Scenario(
                id="integration-chat",
                category=TestCategory.BEHAVIOR,
                prompt="Reply with the word ready.",
                expected="ready",
                metadata={"matcher": "contains"},
            )
        )
    finally:
        adapter.close()

    assert observation.error is None
    assert observation.output.strip()
