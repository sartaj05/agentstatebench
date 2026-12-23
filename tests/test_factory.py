import pytest

from agentstatebench.adapters.factory import (
    available_adapters,
    build_adapter,
    register_adapter,
)
from agentstatebench.adapters.mock import MockAgent
from agentstatebench.adapters.openai_compatible import OpenAICompatibleAdapter


def test_mock_adapter_is_registered() -> None:
    assert "mock" in available_adapters()
    assert isinstance(build_adapter({"type": "mock"}, name="source"), MockAgent)


def test_openai_compatible_adapter_is_registered() -> None:
    adapter = build_adapter(
        {"type": "openai", "model": "test-model"},
        name="source",
    )

    assert isinstance(adapter, OpenAICompatibleAdapter)


def test_custom_adapter_can_be_registered_and_built() -> None:
    adapter_type = "factory-test"
    register_adapter(adapter_type, lambda config, name: MockAgent(config, name=name))

    adapter = build_adapter({"type": adapter_type}, name="custom")

    assert isinstance(adapter, MockAgent)
    assert adapter.name == "custom"


def test_registering_existing_adapter_requires_replace() -> None:
    with pytest.raises(ValueError, match="already registered"):
        register_adapter("mock", lambda config, name: MockAgent(config, name=name))

