from pathlib import Path


def test_readme_documents_streaming_and_metrics() -> None:
    readme = (Path(__file__).parents[2] / "README.md").read_text(encoding="utf-8")

    assert "--output -" in readme
    assert "latency percentiles" in readme
    assert "pass rate" in readme
