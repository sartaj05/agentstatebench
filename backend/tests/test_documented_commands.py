from pathlib import Path


def test_readme_documents_the_current_cli_workflow() -> None:
    readme = (Path(__file__).parents[2] / "README.md").read_text(encoding="utf-8")

    for command in ("validate-report", "quality", "compare", "export-state", "import-state"):
        assert command in readme
    assert "--isolate-scenarios" in readme
