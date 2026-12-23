import json

from agentstatebench.adapters.factory import register_adapter
from agentstatebench.adapters.mock import MockAgent
from agentstatebench.cli import main


class _ClosableMock(MockAgent):
    closed = 0

    def close(self) -> None:
        type(self).closed += 1


def test_doctor_closes_both_adapters(tmp_path) -> None:
    adapter_type = "closable-doctor-test"
    register_adapter(
        adapter_type,
        lambda config, name: _ClosableMock(config, name=name),
        replace=True,
    )
    config_path = tmp_path / "benchmark.json"
    assert main(["init", str(config_path)]) == 0
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["source"]["type"] = adapter_type
    config["target"]["type"] = adapter_type
    config_path.write_text(json.dumps(config), encoding="utf-8")

    _ClosableMock.closed = 0
    assert main(["doctor", str(config_path)]) == 0

    assert _ClosableMock.closed == 2
