from pathlib import Path


def test_release_checklist_matches_version_metadata() -> None:
    repository_root = Path(__file__).parents[2]
    pyproject = Path("pyproject.toml").read_text(encoding="utf-8")
    package = Path("src/agentstatebench/__init__.py").read_text(encoding="utf-8")
    changelog = (repository_root / "CHANGELOG.md").read_text(encoding="utf-8")
    checklist = (repository_root / "docs/release-0.1.1.md").read_text(encoding="utf-8")

    assert 'version = "0.1.1"' in pyproject
    assert '__version__ = "0.1.1"' in package
    assert "## 0.1.1 - 2026-12-23" in changelog
    assert "Create a Git tag `v0.1.1`" in checklist
