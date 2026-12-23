from pathlib import Path


def test_contributor_onboarding_documents_offline_workflow() -> None:
    contributing = Path("CONTRIBUTING.md").read_text(encoding="utf-8")

    assert 'python -m pytest -m "not integration"' in contributing
    assert "Repository map" in contributing
    assert "docs/architecture.md" in contributing


def test_architecture_doc_contains_runtime_and_sequence_diagrams() -> None:
    architecture = Path("docs/architecture.md").read_text(encoding="utf-8")

    assert "flowchart LR" in architecture
    assert "sequenceDiagram" in architecture
    assert "BenchmarkRunner" in architecture
