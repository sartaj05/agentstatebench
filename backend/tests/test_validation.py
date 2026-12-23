import pytest

from agentstatebench.adapters.factory import build_adapter
from agentstatebench.adapters.validation import require_valid_adapter, validate_adapter


def test_mock_adapter_satisfies_runtime_contract() -> None:
    adapter = build_adapter({"type": "mock"}, name="source")

    assert validate_adapter(adapter) == ()


def test_invalid_adapter_reports_missing_contract_members() -> None:
    class InvalidAdapter:
        name = "invalid"

    problems = validate_adapter(InvalidAdapter())

    assert "adapter.run must be callable" in problems
    assert "adapter.export_state must be callable" in problems


def test_validation_rejects_wrong_state_type() -> None:
    class WrongStateAdapter:
        name = "wrong-state"

        def run(self, scenario):
            return None

        def export_state(self):
            return {}

        def import_state(self, state, components):
            return None

    with pytest.raises(ValueError, match="StateSnapshot"):
        require_valid_adapter(WrongStateAdapter())

