from pathlib import Path


def test_ci_runs_benchmark_and_uploads_reports() -> None:
    workflow = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")

    assert "agentstatebench test examples/local-benchmark.json" in workflow
    assert "--format junit" in workflow
    assert "actions/upload-artifact@v4" in workflow

