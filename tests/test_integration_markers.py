from pathlib import Path


def test_optional_integration_tests_are_marked_separately() -> None:
    integration_tests = Path("tests/integration")

    assert integration_tests.exists()
    assert any(integration_tests.glob("test_*.py"))
    assert "integration" in Path("pytest.ini").read_text(encoding="utf-8")
