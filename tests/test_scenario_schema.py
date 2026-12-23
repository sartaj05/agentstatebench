import json
from pathlib import Path

from jsonschema import Draft202012Validator


def _schema() -> dict:
    return json.loads(Path("schemas/scenario.schema.json").read_text(encoding="utf-8"))


def test_scenario_schema_validates_shipped_examples() -> None:
    validator = Draft202012Validator(_schema())

    for path in Path("examples").glob("*-benchmark.json"):
        config = json.loads(path.read_text(encoding="utf-8"))
        for index, scenario in enumerate(config["scenarios"]):
            errors = sorted(validator.iter_errors(scenario), key=lambda error: error.path)
            assert not errors, f"{path} scenario {index}: {errors}"


def test_scenario_schema_requires_core_fields() -> None:
    validator = Draft202012Validator(_schema())

    errors = list(validator.iter_errors({"id": "missing-prompt", "category": "memory"}))

    assert any("prompt" in error.message for error in errors)
