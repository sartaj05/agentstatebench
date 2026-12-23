from pathlib import Path

REPOSITORY_ROOT = Path(__file__).parents[2]


def test_ci_runs_benchmark_and_uploads_reports() -> None:
    workflow = (REPOSITORY_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")

    assert "agentstatebench test examples/local-benchmark.json" in workflow
    assert "agentstatebench validate-report reports/benchmark.json" in workflow
    assert "--strict" in workflow
    assert "agentstatebench quality reports/benchmark.json" in workflow
    assert "doctor examples/local-benchmark.json --format csv" in workflow
    assert "--baseline latest" in workflow
    assert "--format jsonl" in workflow
    assert "--format csv" in workflow
    assert "--format markdown" in workflow
    assert "--format junit" in workflow
    assert "agentstatebench export-state" in workflow
    assert "actions/upload-artifact@v4" in workflow
    assert "working-directory: backend" in workflow
    assert "path: backend/reports/" in workflow


def test_release_workflow_builds_and_publishes_distribution() -> None:
    workflow = (REPOSITORY_ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")

    assert "types: [published]" in workflow
    assert "python -m build --sdist --wheel" in workflow
    assert "python -m twine check dist/*" in workflow
    assert "actions/download-artifact@v4" in workflow
    assert "pypa/gh-action-pypi-publish@release/v1" in workflow
    assert "id-token: write" in workflow
    assert "packages-dir: backend/dist/" in workflow

