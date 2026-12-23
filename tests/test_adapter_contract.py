import pytest

from agentstatebench.adapters.mock import MockAgent
from agentstatebench.testing import assert_adapter_contract
from examples.custom_adapter import ExampleAdapter


def build_mock_adapter(config: dict, name: str) -> MockAgent:
    return MockAgent(config, name=name)


def build_example_adapter(config: dict, name: str) -> ExampleAdapter:
    return ExampleAdapter(config, name=name)


@pytest.mark.parametrize(
    ("factory", "adapter_name"),
    [
        (build_mock_adapter, "mock"),
        (build_example_adapter, "example"),
    ],
)
def test_adapter_contract(factory, adapter_name: str) -> None:
    assert_adapter_contract(factory)
