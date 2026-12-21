from pathlib import Path


def test_ci_runs_benchmark_and_uploads_reports() -> None:
    workflow = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")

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

